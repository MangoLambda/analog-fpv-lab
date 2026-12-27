# Analog FPV Lab

Compare two analog video receivers on the same signal. Try the live preview, then run a native benchmark to measure picture quality, buffering and estimated processing time. Use the included clip, a moving test chart, your own media or an IQP1 recording. No goggles or radio are needed.

The lab started in [upstream PR #53](https://github.com/tinkerglass-org/tinkerglass-mod-analog/pull/53). It builds the receiver from [the upstream receiver project](https://github.com/tinkerglass-org/tinkerglass-mod-analog), pinned as a Git submodule in `mod/`. The simulator, sample video and tests live here.

## Quick start

Install Git and Docker with Compose v2 and Linux containers. Clone with the receiver included.

```sh
git clone --recurse-submodules https://github.com/MangoLambda/analog-fpv-lab.git
cd analog-fpv-lab/simulator
```

| Platform | Start | Stop |
| --- | --- | --- |
| Windows | Double-click **Start Analog Lab.bat** | **Stop Analog Lab.bat** |
| macOS | Double-click **Start Analog Lab.command** | **Stop Analog Lab.command** |
| Linux | `./start.sh` | `./stop.sh` |

If you already cloned the repo, run `git submodule update --init --recursive` from the repository root. Repeat after pulling updates. GitHub source ZIPs omit the receiver.

The launcher opens the lab in your browser. Start with **Baseline check** and click **Run benchmark**. The two independent receivers should produce identical pictures. Reports stay in `simulator/results/`. The latency estimate covers phase input through scaled row availability and excludes display scanout and USB transport.

- [Using the player, Docker and Linux or WSL](simulator/README.md)
- [Weak signal recovery, measured sensitivity and outages against #49](docs/rescue/README.md)
- [Unified receiver combining four antenna methods and benchmarks against #49](docs/unified/README.md)
- [Simulated flights, sensitivity sweeps and receiver experiments](docs/flight/README.md)
- [Four-antenna benchmarks against #49 and replay instructions](docs/antenna/README.md)
- [Running benchmarks and interpreting scores](simulator/lab/README.md)
- [Adding a receiver experiment](simulator/experiments/README.md)
- [Replaying IQP1 recordings](simulator/lab/replay/README.md)

## Testing a receiver update

The submodule fixes the receiver version for each lab revision. Docker includes C sources and headers throughout `mod/`, preserving relative includes such as `view/picture.h` loading `../tone.h`.

To try a new receiver revision, check it out in `mod/` and run the same checks as CI from the repository root.

```sh
docker build -f simulator/Dockerfile -t analog-lab-test .
docker run --rm --network none analog-lab-test python3 simulator/lab/check.py --trial simulator/lab/example
```

Review any decoder changes and commit the updated `mod` pointer with the corresponding lab changes. To restore the recorded revision, run `git submodule update --init --recursive` before staging the pointer.

## Credits and license

Analog Lab is licensed under [AGPL-3.0-or-later](LICENSE). See [NOTICE](NOTICE), [third-party notices](THIRD-PARTY-NOTICES) and the [sample video credit](simulator/README.md#sample-video-and-licensing).

toolya — https://toolya.dev
