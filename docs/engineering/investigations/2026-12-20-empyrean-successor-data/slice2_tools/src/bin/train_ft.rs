//! Deterministic Slice 2 trainer continuing from Empyrean I's final checkpoint (`vex1-40` + optimiser_state).
//! Usage: train_ft CKPT_DIR TRAIN.bf HOLDOUT.bf OUT_DIR NAME SUPERBATCHES BATCHES_PER_SUPERBATCH LR
//! Leaves first-own-network-data/vexnet/src/bin/train.rs completely untouched.
use bullet_lib::{
    game::inputs::Chess768,
    nn::optimiser::AdamW,
    trainer::{
        save::SavedFormat,
        schedule::{TrainingSchedule, TrainingSteps, lr, wdl},
        settings::{LocalSettings, TestDataset},
    },
    value::{ValueTrainerBuilder, loader::DirectSequentialDataLoader},
};

const HIDDEN: usize = 256;
const SCALE: f32 = 400.0;
const QA: i16 = 255;
const QB: i16 = 64;
const SEED: u64 = 20261220;

fn main() {
    let a: Vec<String> = std::env::args().collect();
    assert_eq!(a.len(), 9, "usage: train_ft CKPT_DIR TRAIN.bf HOLDOUT.bf OUT_DIR NAME SUPERBATCHES BATCHES LR");
    let ckpt = &a[1];
    let train_bf = &a[2];
    let hold_bf = &a[3];
    let out_dir = &a[4];
    let name = &a[5];
    let supers: usize = a[6].parse().unwrap();
    let batches: usize = a[7].parse().unwrap();
    let learning_rate: f32 = a[8].parse().unwrap();

    println!(
        "train_ft config: ckpt={ckpt} train={train_bf} holdout={hold_bf} out={out_dir} name={name} supers={supers} batches={batches} lr={learning_rate} init_seed={SEED}"
    );

    let mut trainer = ValueTrainerBuilder::default()
        .dual_perspective()
        .optimiser(AdamW)
        .inputs(Chess768)
        .seed(SEED)
        .save_format(&[
            SavedFormat::id("l0w").round().quantise::<i16>(QA),
            SavedFormat::id("l0b").round().quantise::<i16>(QA),
            SavedFormat::id("l1w").round().quantise::<i16>(QB),
            SavedFormat::id("l1b").round().quantise::<i16>(QA * QB),
        ])
        .loss_fn(|output, target| output.sigmoid().squared_error(target))
        .build(|builder, stm, ntm| {
            let l0 = builder.new_affine("l0", 768, HIDDEN);
            let l1 = builder.new_affine("l1", 2 * HIDDEN, 1);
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

    for fen in [
        "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1 | 0 | 0.5",
        "rnb1kbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1 | 0 | 0.5",
        "rnb1kbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR b KQkq - 0 1 | 0 | 0.5",
    ] {
        println!("eval {:.2} cp {fen}", SCALE * trainer.eval(fen));
    }
}
