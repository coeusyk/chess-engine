//! Parameterized R3 trainer covering continuation fine-tunes, scratch H=256/512/1024,
//! crelu vs screlu, single-head vs MaterialCount<8> output buckets, MSE vs stable BCE loss,
//! and optional StepLR checkpoint resume for short flock reservations.
//!
//! Usage:
//!   train_r3 ft      CKPT_DIR TRAIN.bf HOLDOUT.bf OUT_DIR NAME SUPERBATCHES BATCHES LR
//!   train_r3 scratch TRAIN.bf HOLDOUT.bf OUT_DIR NAME HIDDEN ACT OB LOSS SEED START_SB END_SB BATCHES SAVE_RATE RESUME_OR_NONE

use bullet_compiler::tensor::operation::Unary;
use bullet_lib::{
    game::{inputs::Chess768, outputs::MaterialCount},
    nn::optimiser::AdamW,
    trainer::{
        save::SavedFormat,
        schedule::{TrainingSchedule, TrainingSteps, lr, wdl},
        settings::{LocalSettings, TestDataset},
    },
    value::{ValueTrainerBuilder, loader::DirectSequentialDataLoader},
};

const SCALE: f32 = 400.0;
const QA: i16 = 255;
const QB: i16 = 64;
const FT_SEED: u64 = 20261220;

const PROBE_FENS: &[&str] = &[
    "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1 | 0 | 0.5",
    "rnb1kbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1 | 0 | 0.5",
    "rnb1kbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR b KQkq - 0 1 | 0 | 0.5",
    "4k3/8/8/8/8/8/4P3/4K3 w - - 0 1 | 0 | 0.5",
    "8/8/8/4k3/8/8/3KR3/8 w - - 0 1 | 0 | 0.5",
];

fn run_ft(a: &[String]) {
    assert_eq!(a.len(), 8, "ft usage: CKPT TRAIN.bf HOLDOUT.bf OUT_DIR NAME SUPERS BATCHES LR");
    let (ckpt, train_bf, hold_bf, out_dir, name) = (&a[0], &a[1], &a[2], &a[3], &a[4]);
    let supers: usize = a[5].parse().unwrap();
    let batches: usize = a[6].parse().unwrap();
    let learning_rate: f32 = a[7].parse().unwrap();

    println!(
        "train_r3 ft: ckpt={ckpt} train={train_bf} holdout={hold_bf} out={out_dir} name={name} hidden=256 act=crelu ob=1 loss=mse supers={supers} batches={batches} lr={learning_rate} init_seed={FT_SEED}"
    );
    let mut trainer = ValueTrainerBuilder::default()
        .dual_perspective()
        .optimiser(AdamW)
        .inputs(Chess768)
        .seed(FT_SEED)
        .save_format(&[
            SavedFormat::id("l0w").round().quantise::<i16>(QA),
            SavedFormat::id("l0b").round().quantise::<i16>(QA),
            SavedFormat::id("l1w").round().quantise::<i16>(QB),
            SavedFormat::id("l1b").round().quantise::<i16>(QA * QB),
        ])
        .loss_fn(|output, target| output.sigmoid().squared_error(target))
        .build(|builder, stm, ntm| {
            let l0 = builder.new_affine("l0", 768, 256);
            let l1 = builder.new_affine("l1", 512, 1);
            l1.forward(l0.forward(stm).crelu().concat(l0.forward(ntm).crelu()))
        });
    trainer.load_from_checkpoint(ckpt);
    let schedule = TrainingSchedule {
        net_id: name.clone(),
        eval_scale: SCALE,
        steps: TrainingSteps { batch_size: 16_384, batches_per_superbatch: batches, start_superbatch: 1, end_superbatch: supers },
        wdl_scheduler: wdl::ConstantWDL { value: 0.0 },
        lr_scheduler: lr::ConstantLR { value: learning_rate },
        save_rate: 1,
    };
    let settings = LocalSettings { threads: 4, test_set: Some(TestDataset { path: hold_bf, freq: 64 }), output_directory: out_dir, batch_queue_size: 64 };
    trainer.run(&schedule, &settings, &DirectSequentialDataLoader::new(&[train_bf]));
    for fen in PROBE_FENS {
        println!("eval {:.4} cp {fen}", SCALE * trainer.eval(fen));
    }
}

fn run_scratch_ob1(
    train_bf: &str,
    hold_bf: &str,
    out_dir: &str,
    name: &str,
    hidden: usize,
    use_screlu: bool,
    use_bce: bool,
    seed: u64,
    start_sb: usize,
    end_sb: usize,
    batches: usize,
    save_rate: usize,
    resume: Option<&str>,
) {
    let base = ValueTrainerBuilder::default()
        .dual_perspective()
        .optimiser(AdamW)
        .inputs(Chess768)
        .seed(seed)
        .save_format(&[
            SavedFormat::id("l0w").round().quantise::<i16>(QA),
            SavedFormat::id("l0b").round().quantise::<i16>(QA),
            SavedFormat::id("l1w").round().quantise::<i16>(QB),
            SavedFormat::id("l1b").round().quantise::<i16>(QA * QB),
        ]);
    let mut trainer = if use_bce {
        assert!(!use_screlu, "screlu+bce not used");
        // Stable logit cross-entropy: max(x,0) - x*t + log(1 + exp(-|x|))
        // Identical optimum z* = cp/400 as MSE on sigmoid(cp/400), non-vanishing gradient (p - t).
        base.loss_fn(|output, target| {
            output.relu() - output * target + ((-output.abs()).exp() + 1.0f32).unary(Unary::Log)
        })
        .build(|builder, stm, ntm| {
            let l0 = builder.new_affine("l0", 768, hidden);
            let l1 = builder.new_affine("l1", 2 * hidden, 1);
            l1.forward(l0.forward(stm).crelu().concat(l0.forward(ntm).crelu()))
        })
    } else if use_screlu {
        base.loss_fn(|output, target| output.sigmoid().squared_error(target))
            .build(|builder, stm, ntm| {
                let l0 = builder.new_affine("l0", 768, hidden);
                let l1 = builder.new_affine("l1", 2 * hidden, 1);
                l1.forward(l0.forward(stm).screlu().concat(l0.forward(ntm).screlu()))
            })
    } else {
        base.loss_fn(|output, target| output.sigmoid().squared_error(target))
            .build(|builder, stm, ntm| {
                let l0 = builder.new_affine("l0", 768, hidden);
                let l1 = builder.new_affine("l1", 2 * hidden, 1);
                l1.forward(l0.forward(stm).crelu().concat(l0.forward(ntm).crelu()))
            })
    };
    if let Some(ckpt) = resume {
        trainer.load_from_checkpoint(ckpt);
    }
    let schedule = TrainingSchedule {
        net_id: name.to_string(),
        eval_scale: SCALE,
        steps: TrainingSteps { batch_size: 16_384, batches_per_superbatch: batches, start_superbatch: start_sb, end_superbatch: end_sb },
        wdl_scheduler: wdl::ConstantWDL { value: 0.0 },
        lr_scheduler: lr::StepLR { start: 0.001, gamma: 0.1, step: 18 },
        save_rate,
    };
    let settings = LocalSettings { threads: 4, test_set: Some(TestDataset { path: hold_bf, freq: 64 }), output_directory: out_dir, batch_queue_size: 64 };
    trainer.run(&schedule, &settings, &DirectSequentialDataLoader::new(&[train_bf]));
    for fen in PROBE_FENS {
        println!("eval {:.4} cp {fen}", SCALE * trainer.eval(fen));
    }
}

fn run_scratch_ob8(
    train_bf: &str,
    hold_bf: &str,
    out_dir: &str,
    name: &str,
    hidden: usize,
    use_screlu: bool,
    seed: u64,
    start_sb: usize,
    end_sb: usize,
    batches: usize,
    save_rate: usize,
    resume: Option<&str>,
) {
    let base = ValueTrainerBuilder::default()
        .dual_perspective()
        .optimiser(AdamW)
        .inputs(Chess768)
        .output_buckets(MaterialCount::<8>)
        .seed(seed)
        .save_format(&[
            SavedFormat::id("l0w").round().quantise::<i16>(QA),
            SavedFormat::id("l0b").round().quantise::<i16>(QA),
            SavedFormat::id("l1w").round().quantise::<i16>(QB).transpose(),
            SavedFormat::id("l1b").round().quantise::<i16>(QA * QB),
        ])
        .loss_fn(|output, target| output.sigmoid().squared_error(target));
    let mut trainer = if use_screlu {
        base.build(|builder, stm, ntm, buckets| {
            let l0 = builder.new_affine("l0", 768, hidden);
            let l1 = builder.new_affine("l1", 2 * hidden, 8);
            l1.forward(l0.forward(stm).screlu().concat(l0.forward(ntm).screlu())).select(buckets)
        })
    } else {
        base.build(|builder, stm, ntm, buckets| {
            let l0 = builder.new_affine("l0", 768, hidden);
            let l1 = builder.new_affine("l1", 2 * hidden, 8);
            l1.forward(l0.forward(stm).crelu().concat(l0.forward(ntm).crelu())).select(buckets)
        })
    };
    if let Some(ckpt) = resume {
        trainer.load_from_checkpoint(ckpt);
    }
    let schedule = TrainingSchedule {
        net_id: name.to_string(),
        eval_scale: SCALE,
        steps: TrainingSteps { batch_size: 16_384, batches_per_superbatch: batches, start_superbatch: start_sb, end_superbatch: end_sb },
        wdl_scheduler: wdl::ConstantWDL { value: 0.0 },
        lr_scheduler: lr::StepLR { start: 0.001, gamma: 0.1, step: 18 },
        save_rate,
    };
    let settings = LocalSettings { threads: 4, test_set: Some(TestDataset { path: hold_bf, freq: 64 }), output_directory: out_dir, batch_queue_size: 64 };
    trainer.run(&schedule, &settings, &DirectSequentialDataLoader::new(&[train_bf]));
    for fen in PROBE_FENS {
        println!("eval {:.4} cp {fen}", SCALE * trainer.eval(fen));
    }
}

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    match a.first().map(String::as_str) {
        Some("ft") => run_ft(&a[1..]),
        Some("scratch") => {
            assert_eq!(a.len(), 15, "scratch usage: TRAIN.bf HOLDOUT.bf OUT_DIR NAME HIDDEN ACT OB LOSS SEED START_SB END_SB BATCHES SAVE_RATE RESUME_OR_NONE");
            let (train_bf, hold_bf, out_dir, name) = (&a[1], &a[2], &a[3], &a[4]);
            let hidden: usize = a[5].parse().unwrap();
            let act = a[6].as_str();
            let ob: usize = a[7].parse().unwrap();
            let loss = a[8].as_str();
            let seed: u64 = a[9].parse().unwrap();
            let start_sb: usize = a[10].parse().unwrap();
            let end_sb: usize = a[11].parse().unwrap();
            let batches: usize = a[12].parse().unwrap();
            let save_rate: usize = a[13].parse().unwrap();
            let resume = if a[14] == "none" { None } else { Some(a[14].as_str()) };
            println!(
                "train_r3 scratch: train={train_bf} holdout={hold_bf} out={out_dir} name={name} hidden={hidden} act={act} ob={ob} loss={loss} seed={seed} sb={start_sb}..={end_sb} batches={batches} save_rate={save_rate} resume={resume:?}"
            );
            assert!(act == "crelu" || act == "screlu");
            assert!(ob == 1 || ob == 8);
            assert!(loss == "mse" || loss == "bce");
            if ob == 8 {
                assert!(loss == "mse");
                run_scratch_ob8(train_bf, hold_bf, out_dir, name, hidden, act == "screlu", seed, start_sb, end_sb, batches, save_rate, resume);
            } else {
                run_scratch_ob1(train_bf, hold_bf, out_dir, name, hidden, act == "screlu", loss == "bce", seed, start_sb, end_sb, batches, save_rate, resume);
            }
        }
        _ => panic!("usage: train_r3 ft ... | train_r3 scratch ..."),
    }
}
