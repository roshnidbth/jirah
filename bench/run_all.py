"""Collect the evidence for every test and tuning set, on one or several GPUs. It can be stopped and started again.

python bench/public.py                                  # fetch the public benchmarks first
python bench/run_all.py --model bharatgenai/Patram1.5-7B --int8            # one 16 GB GPU
python bench/run_all.py --model bharatgenai/Patram1.5-7B --int8 --gpus 2   # shares the pages between two GPUs
"""

import argparse, os, pathlib, subprocess, sys, time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "bench")]


def main():
    from evaluate import BEYOND, TEST, TUNE

    a = argparse.ArgumentParser()
    a.add_argument("--model", default="bharatgenai/Patram1.5-7B")
    a.add_argument("--int8", action="store_true")
    a.add_argument("--gpus", type=int, default=1)
    a.add_argument("--gpu", type=int)
    a.add_argument("--hours", type=float, default=1000)
    a.add_argument("--sets", default=",".join([*TUNE, *TEST, *BEYOND]))
    a = a.parse_args()
    end = time.time() + 3600 * a.hours
    if a.gpus > 1 and a.gpu is None:
        runs = [
            subprocess.Popen(
                [sys.executable, "-u", __file__, *sys.argv[1:], "--gpu", str(g)],
                env=dict(os.environ, CUDA_VISIBLE_DEVICES=str(g)),
            )
            for g in range(a.gpus)
        ]
        sys.exit(max(r.wait() for r in runs))
    from jirah.local import LocalPatram
    from run_patram import collect

    g = a.gpu or 0
    patram = LocalPatram(a.model, int8=a.int8)
    label = f"in process, {'8-bit weights' if a.int8 else str(patram.dtype).split('.')[-1]}"
    bad = []
    for name in a.sets.split(","):
        src = ROOT / {**TEST, **TUNE, **BEYOND}[name]
        if src.exists():
            bad += collect(
                patram,
                label,
                src,
                ROOT / "results" / "raw" / (f"{name}.jsonl" if a.gpus == 1 else f"{name}.{g}.jsonl"),
                part=f"{g}/{a.gpus}",
                log=lambda s: print(f"[gpu {g}] {name} {s}", flush=True),
                stop=lambda: time.time() > end,
            )
        else:
            print("not found:", src, flush=True)
            bad.append(name)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
