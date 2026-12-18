//! Trains one (768 -> 256)x2 -> 1 clipped-ReLU network for Vex. Usage: train TRAIN.bf HOLDOUT.bf OUT_DIR NAME SUPERBATCHES BATCHES_PER_SUPERBATCH SAVE_RATE
//! Based on bullet's examples/simple.rs. Changed: width 256 (128), clipped ReLU (squared clipped ReLU), no game results (0.75), a holdout, a fixed seed.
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
const SEED: u64 = 20261217;

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let n = |i: usize| a[i].parse::<usize>().unwrap();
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
    let schedule = TrainingSchedule {
        net_id: a[4].clone(),
        eval_scale: SCALE,
        steps: TrainingSteps { batch_size: 16_384, batches_per_superbatch: n(6), start_superbatch: 1, end_superbatch: n(5) },
        wdl_scheduler: wdl::ConstantWDL { value: 0.0 },
        lr_scheduler: lr::StepLR { start: 0.001, gamma: 0.1, step: 18 },
        save_rate: n(7),
    };
    let settings = LocalSettings { threads: 4, test_set: Some(TestDataset { path: &a[2], freq: 64 }), output_directory: &a[3], batch_queue_size: 64 };
    trainer.run(&schedule, &settings, &DirectSequentialDataLoader::new(&[&a[1]]));
    for fen in ["rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1 | 0 | 0.5", "rnb1kbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1 | 0 | 0.5", "rnb1kbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR b KQkq - 0 1 | 0 | 0.5"] {
        println!("eval {:.2} cp {fen}", SCALE * trainer.eval(fen));
    }
}
