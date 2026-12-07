# Design

This describes the system as it exists on `main`. Anything that is planned but not built is listed under Deferred Decisions or Open Technical Questions, not in the sections above them.

## Overview

Researchers at OSU and PNNL record broadband echosounder data from autonomous, moored platforms and want to count the fish in it. Individual fish show up in an echogram as short bright traces, and the hard cases are fish that pass close together or cross, where simple methods merge them or lose them.

The repository currently does two things:

- **Turns echosounder recordings into echogram images.** The current recordings are AR59_2 Phase4 broadband files in netCDF (`.nc`) format. Each file holds about 5 minutes of data (150 pings) as an uncalibrated echo envelope.
- **Detects and counts fish in echogram images.** A YOLO11n object detector, fine-tuned on hand-labeled echograms, puts a box on each fish, and the count is the number of boxes. A brightness-threshold counter with no machine learning serves as the baseline.
Inputs are `.nc` recordings or echogram PNGs. Outputs are echogram PNGs, a fish count per image, scores against hand labels (count error, precision, recall) and comparison pictures. The users are the project team and the partner researchers, working from the command line.

The detector in the repo was trained on six 70 kHz echograms from an earlier dataset, which were labeled in Label Studio. Labeling has since moved to Roboflow, and the team has labeled a couple hundred AR59 echograms there, rendered with `convert_nc_data/convert_nc.py`. Those labels live in Roboflow and are not in the repository yet, so nothing in the code uses them. Tracking fish across pings is not built.

## Architecture

All parts are standalone Python scripts run from the command line. They share data through files on disk, not through a library or service.

```mermaid
flowchart LR
    subgraph render["Echogram rendering (AR59 .nc)"]
        NC[".nc files<br/>compressed_env"] --> PE["plot_echogram.py"]
        NC --> CN["convert_nc_data/convert_nc.py<br/>rangecomp_convert_nc.py"]
        PE --> AI["AR59_echogram_images/<br/>2400x1800 PNG"]
        CN --> CI["Echograms/, RangeCompEchograms/<br/>150x1876 PNG"]
    end

    subgraph detect["Detection and counting"]
        TD["training_data/<br/>6 labeled 640x640 PNG"] --> BD["build_dataset.py"]
        YL["project_annotations_yolo/labels/"] --> BD
        BD --> DS["dataset/<br/>320 px tiles + data.yaml"]
        DS --> TR["train.py<br/>YOLO11n"]
        TR --> W["models/yolo11n_fish.pt"]
        W --> CF["count_fish.py"]
        TD --> CF
        TD --> BT["baseline_threshold.py"]
        CF --> OUT["count, precision,<br/>recall, overlay PNG"]
        BT --> OUT
        W --> VZ["visualize.py"] --> CMP["comparisons/"]
        DS --> VD["visualize_dataset.py"] --> HTML["dataset_visualization/"]
    end

    subgraph label["Labeling (outside the repo)"]
        LS["Label Studio<br/>(original 6, no longer used)"] -->|YOLO export| YL
        CI --> RF["Roboflow<br/>AR59 labels"]
        RF -.->|not exported to the repo yet| BD
        W -.-> PL["prelabel.py<br/>(not used)"]
    end

    subgraph side["Other parts"]
        KP["project_annotations.json<br/>keypoints"] --> PR["process.py"] --> PD["processed_dataset/<br/>tiles + density maps"]
        SIM["fish_stamp_sim.py"] --> SD["synthetic_data/"]
        S3["NOAA S3 bucket"] --> DP["dataset_pull.py"]
        RAW["EK80 .raw"] --> TS["transducer_settings.py"]
    end
```

How the main path works:

1. **Rendering.** `plot_echogram.py` converts the envelope to dB (`20*log10`), keeps 5 to 20 m of range, maps -70 to -40 dB onto gray, and saves a 2400x1800 PNG. `convert_nc.py` saves one pixel per ping and per range sample over the full range, scaling each file between its own 1st and 99.5th percentile. `rangecomp_convert_nc.py` does the same after adding a `20*log10(range)` spreading correction (absorption is set to 0).
2. **Dataset building.** `build_dataset.py` splits each labeled echogram by time before tiling: the first 70% of pings (x < 448 on a 640 px image) go to training and the last 30% to validation. It then cuts 320 px tiles with a 160 px stride. Boxes are clipped to each tile, and dropped if less than 40% of the box is left inside.
3. **Training.** `train.py` fine-tunes a pretrained YOLO11n on CPU for up to 80 epochs (patience 30). Augmentation is limited to left/right flips, small brightness changes and mosaic. Hue, saturation, vertical flips and rotation are off, since brightness is echo strength and depth direction matters. Ultralytics keeps the weights from the best validation epoch.
4. **Counting.** `count_fish.py` runs the model once on the full image at its own size, so fish are the same pixel size as in the tiles. It keeps boxes at confidence 0.25 or higher and removes duplicates with ultralytics NMS at IoU 0.3. The count is the number of boxes left. Boxes sitting inside other boxes are kept on purpose, because about 3% of labeled fish (25 of 914) sit mostly inside another labeled fish.
5. **Baseline.** `baseline_threshold.py` keeps pixels with mean gray of 150 or more, closes small gaps (5x5), groups touching pixels (8-connected) into blobs, drops blobs under 12 px, and counts one fish per blob.
6. **Scoring.** `common.py` matches predicted boxes to labeled boxes one to one at IoU 0.3 or more, best overlaps first, and reports count, count error, precision and recall. With `--xmin 448`, only boxes centered in the held-out pings are scored, for both the model and the baseline.

Results recorded in the README for the held-out pings of the six labeled images (267 labeled fish): YOLO11n at confidence 0.25 counted 263 fish, with recall 0.72 and precision 0.73. The threshold baseline counted 118, with recall between 5% and 34% per image.

## Interfaces and Contracts

All scripts are run from the repository root unless noted. Paths in brackets are defaults.

### Rendering

| Script | Arguments | Reads | Writes |
|---|---|---|---|
| `plot_echogram.py` | none (input and output folders are set in the file) | `raw_image_files/*.nc` | `images/<stem>.png`, 2400x1800 RGBA, 5 to 20 m, -70 to -40 dB |
| `convert_nc_data/convert_nc.py` | none, run from inside `convert_nc_data/` | `NC_data/*.nc` | `Echograms/<stem>.png`, grayscale, width = pings, height = range samples |
| `convert_nc_data/rangecomp_convert_nc.py` | none, run from inside `convert_nc_data/` | `NC_data/*.nc` | `RangeCompEchograms/<stem>.png`, same layout, range compensated |

`plot_echogram.py` reads with `netCDF4`. The two converters read the same files with `h5py`. All three read `compressed_env` as (time, range), plus `range` in meters and `time` in seconds since 1970. `plot_echogram.py` draws 5 m at the bottom of the image and 20 m at the top. The converters put the nearest range at the top.

### Detection, counting and labeling

| Script | Arguments | Reads | Writes |
|---|---|---|---|
| `build_dataset.py` | `image labels out` (folders or a single image and label file), `--tile [320]`, `--stride [160]`, `--val-frac [0.3]` | PNGs and YOLO label files, paired by name | `out/images/{train,val}/`, `out/labels/{train,val}/`, `out/data.yaml` |
| `train.py` | `data` (path to data.yaml), `--epochs [80]`, `--model [yolo11n.pt]`, `--imgsz [320]`, `--project [runs]`, `--name [fish]` | the tiled dataset | `runs/fish/weights/best.pt` plus training plots |
| `count_fish.py` | `image`, `--weights` (required), `--conf [0.25]`, `--iou [0.3]`, `--surface-rows [0]`, `--xmin [0]`, `--labels`, `--out` | one PNG, optionally its labels | prints the count and, with labels, the scores; `--out` saves an overlay (labels green, predictions yellow) |
| `baseline_threshold.py` | `image`, `--thresh [150]`, `--min-area [12]`, `--surface-rows [0]`, `--xmin [0]`, `--labels`, `--out` | one PNG, optionally its labels | same printout and overlay as `count_fish.py` |
| `visualize.py` | `images labels`, `--weights` (required), `--conf [0.25]`, `--xmin [448]`, `--out [comparisons]` | image and label folders | one 3-panel PNG per image: labels, YOLO, threshold |
| `visualize_dataset.py` | `images labels dataset`, `--out [dataset_visualization]`, `--tile`, `--stride`, `--val-frac`, `--processed-dir` | originals, labels, and the built dataset | an HTML report of tiles, overlaps and kept or dropped boxes |
| `prelabel.py` | `images` (folder), `--weights [models/yolo11n_fish.pt]`, `-o [prelabels.json]`, `--conf [0.2]`, `--url-prefix [/data/local-files/?d=]`, `--root [.]` | a folder of PNGs | a Label Studio tasks file with the model's boxes as predictions |

`count()` in `count_fish.py` is also imported by `visualize.py` and `prelabel.py`, so all three use the same detection and duplicate removal. `prelabel.py` works, but it writes Label Studio tasks, and the team has moved to Roboflow, so it is not part of the labeling workflow.

### Other scripts

| Script | Arguments | What it does |
|---|---|---|
| `process.py` | none (paths set in the file) | Reads keypoint labels from `project_annotations.json` and `training_data/`, cuts 256 px tiles with 100 px overlap, and writes a Gaussian density map (sigma 4) per tile to `processed_dataset/` |
| `fish_stamp_sim.py` | `--n`, `--seed`, `--outdir [out_v0]`, `--static`, `--schools`, `--slope`, `--background`, `--demo`, `--check` | Paints synthetic fish onto a 640x640 image and writes the image and YOLO labels with known boxes. `--check` runs its self-tests |
| `dataset_pull.py` | `bucket prefix destination` | Downloads every file under an S3 prefix without credentials, keeping relative paths |
| `transducer_settings.py` | `raw_file` | Prints the channels, transmit type and settings of an EK80 `.raw` file using echopype |

### Label formats

- **YOLO boxes** (`project_annotations_yolo/labels/*.txt`, `synthetic_data/labels/`): one line per fish, `0 cx cy w h`. Class 0 is `fish` (`classes.txt`), and all four values are fractions of the image width and height.
- **Label Studio file names:** the six original labels came from a Label Studio export (the team no longer uses Label Studio), which names each label `<hash>-<image name>.txt`. `pair_labels()` in `common.py` matches on the part after the first dash when the full name does not match.
- **Label Studio JSON exports:** `project_annotations_bounding_box.json` has the same six images as rectangles. `project_annotations.json` has them as keypoints (one point per fish), which `process.py` uses.
- **AR59 labels (Roboflow):** drawn on `convert_nc.py` renders (one pixel per ping and per range sample, full range, per-file percentile scaling), kept in Roboflow and not exported to the repo. The scripts above do not read them yet. Roboflow's YOLO export uses the same line format, but it usually renames files (for example `<name>_png.rf.<hash>.txt`), which `pair_labels()` does not handle.
- **Pre-labels:** `prelabels.json` is a list of tasks. Each one has `data.Image` (the image URL) and a `predictions` entry with `rectanglelabels` results in percent of image size. The names `label`, `image` and `fish` must match the Label Studio project config given in the README.

## Data Model

| Data | Where | Format | Stored in git |
|---|---|---|---|
| AR59_2 Phase4 recordings | `convert_nc_data/NC_data/` (6 files, Nov 1 2021, 12:00 to 14:30) | netCDF: `compressed_env` (150 pings x 1876 range samples, float64, no units attribute), `range` (-0.76 to 100 m), `time` | yes, about 2.3 MB each |
| AR59 echograms | `AR59_echogram_images/` (672 PNGs, Nov 1 to Nov 15 2021) | 2400x1800 RGBA from `plot_echogram.py` | yes, 30.5 MB |
| Converter echograms | `convert_nc_data/Echograms/`, `RangeCompEchograms/` | 150x1876 grayscale | yes |
| Labeled training echograms | `training_data/` (6 PNGs) | 640x640 grayscale, 70 kHz, from the earlier dataset | yes |
| Box labels | `project_annotations_yolo/labels/` | YOLO text, 914 boxes in all | yes |
| AR59 box labels | Roboflow project (a couple hundred images rendered by `convert_nc.py`) | Roboflow annotations | no, not exported yet. Only 6 of the source `.nc` files are in the repo |
| Keypoint and box exports | `project_annotations.json`, `project_annotations_bounding_box.json` | Label Studio JSON | yes |
| Density-map tiles | `processed_dataset/` (96 tiles) | 256x256 PNG plus float32 `.npy` density map | yes, 29.1 MB |
| Synthetic sample | `synthetic_data/` (1 scene) | 640x640 PNG plus YOLO labels | yes |
| Model weights | `models/yolo11n_fish.pt` | ultralytics checkpoint | yes, 5.5 MB |
| Built dataset, training runs, outputs | `dataset/`, `runs/`, `comparisons/`, `dataset_visualization/`, `prelabels.json` | generated | no, listed in `.gitignore` |

Large files are committed directly to git. There is no Git LFS (`.gitattributes` does not exist), and the tracked files at HEAD total about 84 MB. Anything a script regenerates, plus local download folders (`raw/`, `raw2/`, `output/`, `output2/`, `new_images/`) and the base `yolo11n.pt` and `yolo11s.pt` downloads, is excluded by `.gitignore`.

The AR59 envelope is uncalibrated. `convert_nc.py` notes in a comment that its output "is not calibrated Sv", so gray levels are relative echo strength, not a physical unit.

## Deployment

Everything runs locally on team members' laptops, on CPU. There is no server, container or scheduled job.

Setup:

```bash
pip install -r requirements.txt          # ultralytics (brings PyTorch), scipy, numpy, pillow
pip install boto3 echopype matplotlib    # data download, EK80 inspection, plot_echogram.py
```

`requirements.txt` only covers the detection pipeline. `plot_echogram.py` also needs `netCDF4`, the two converters need `h5py`, and `process.py` needs `opencv-python`, and none of these is listed anywhere.

The walking skeleton that runs end to end on the sample data in the repo:

```bash
python build_dataset.py training_data project_annotations_yolo/labels dataset
python train.py dataset/data.yaml
python count_fish.py training_data/D20230803-T234016_70kHz-2.png --weights models/yolo11n_fish.pt \
  --conf 0.25 --labels project_annotations_yolo/labels/002a0c0b-D20230803-T234016_70kHz-2.txt --xmin 448
python baseline_threshold.py training_data/D20230803-T234016_70kHz-2.png \
  --labels project_annotations_yolo/labels/002a0c0b-D20230803-T234016_70kHz-2.txt --xmin 448
```

The training step can be skipped by using the committed `models/yolo11n_fish.pt`.

**CI:** there is no CI. The repository has no `.github/workflows/` and no test suite. The only automated check is `python fish_stamp_sim.py --check`, which nothing runs automatically. CONTRIBUTING.md calls for GitHub Actions CI with unit and integration tests, and a lint and secrets check, but none of it exists yet.

**Merge gate:** `main` has a branch protection rule, so every merge needs a pull request approved by a teammate. Review is currently the only check before code reaches `main`.

**TODO:** the deployment target is not recorded anywhere in the repo. Decide and write down where the pipeline is meant to run beyond laptops (OSU HPC, a partner machine, or a cloud runner), which environment it uses, and which command CI should run as the end-to-end check on sample data.

## Deferred Decisions

These are left open on purpose:

- **Final model architecture.** YOLO11n is the working detector, chosen because it trains on a laptop CPU with only six labeled images. A density-map approach (`process.py`) and synthetic training data (`fish_stamp_sim.py`) have been prototyped but are not connected to training or counting.
- **Tracking across pings.** Counting is per box in a single image. No step links detections from ping to ping, so a fish is not tracked over time and crossings are not resolved.
- **Whether `convert_nc.py` stays the standard rendering.** It is the one the AR59 labels were drawn on, so changing its settings now would mean the existing labels no longer line up. `plot_echogram.py` and `rangecomp_convert_nc.py` render the same files differently (range window, brightness scaling, size, orientation), and none of the three matches the 640x640 training echograms.
- **Calibration.** The AR59 envelope is used as relative dB. Converting to calibrated Sv is not attempted.
- **Real-time versus batch processing.** Everything is batch, file by file.
- **Long-term storage for data and outputs.** Data and weights are committed to git for now. Moving them to Git LFS or outside storage has not been decided.
- **Interactive tools for exploring tracks and counts.** Only static PNGs and one HTML report exist.

## Open Technical Questions

- Which machine learning approach is most effective for estimating fish abundance from broadband acoustic detections?
- How should crossing, overlapping and merging fish tracks be represented to minimize identity switching?
- What acoustic features provide the strongest signal for distinguishing individual fish in dense assemblages?
- What evaluation metrics best measure counting accuracy and, later, trajectory reconstruction?
- Is `compressed_env` an amplitude or a power envelope? All three renderers use `20*log10`, which assumes amplitude. `plot_echogram.py` notes that it should be `10*log10` if the values are already power.
- Does a detector trained on 70 kHz echograms from another instrument work on AR59 broadband echograms, and what rendering makes them look alike?
- How do the Roboflow AR59 labels get into the pipeline? They need to be exported in YOLO format, stored somewhere the scripts can read (in the repo or outside it), and paired with their images, which `pair_labels()` cannot do with Roboflow's renamed files. The labeled images came from `convert_nc.py`, whose output is 150 px wide and 1876 px tall over the full 0 to 100 m range, very different from the 640x640 tiles the current model was trained on, so the tiling and model settings will likely need to change.
- How should the AR59 data be split so that evaluation uses recordings the model never saw? The current scores come from held-out pings of the same six recordings used for training, and that held-out set is also used to pick the best epoch.
- What range window should be counted? Below about 20 to 25 m, the fish traces overlap too much to tell apart by eye.
- Should the transducer near-field band be masked? `count_fish.py` and `baseline_threshold.py` have a `--surface-rows` option for it, which is off by default because it removed real fish on the training images.
