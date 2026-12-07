# Risks

This is the project's only risk register. It covers business, technical, and team risks in one ranked list, plus every outside prerequisite the project waits on. We update it at every sprint planning and in the same pull request as any change that affects a risk.

Last reviewed 2026-12-06.

## Objective

By the end of spring term, deliver a fish counting model that links echosounder detections into tracks, beats a baseline tracker on held-out data, and comes with a documented codebase, report, and presentation.

## How we rank

Likelihood and impact are each high (H), medium (M), or low (L), judged against the objective above. The list is sorted with the highest risks at the top. We will act on the top five and watch the rest. When a risk’s trigger happens, we add it to the board as an issue and link the issue here.

Team roles are Marshall Arnold (PM), Gage Shinneman (AI Coordinator), Andrew Platt (Quality Owner), and Carter Deal (Documentation Owner).

## Changes since last checkpoint

- Closed R-1. We chose the AR59_2 Phase4 broadband netCDF recordings, added them to the repo in PR #11 and PR #12, and have labeled a couple hundred AR59 echograms.
- R-4 re-planned. CI isn't set up yet, so its date moved from 2026-11-30 to 2027-01-12. Raised to H/M, since counting and metrics code is now on main without tests.
- R-2 updated. The threshold baseline exists, and the YOLO11n detector beats it on counts. There is still no tracker and no crossing test set.
- R-3 now covers bounding boxes in Roboflow instead of tracks.
- R-6 updated. Training runs in minutes on a laptop CPU, so the HPC account isn't needed yet and its start-by date is replaced.
- R-5 checked at the start of finals week. Its trigger has not happened.
- New: R-7 (results are optimistic because we have few labeled recordings), R-8 (AR59 labels only exist in Roboflow), R-9 (AR59 data is uncalibrated), R-10 (Ultralytics is AGPL-3.0).
- Re-sorted by rank, fixed a typo in the roles line, and updated the outside prerequisites.

## Open risks

### R-7. Our results look better than they will on new recordings

| | |
| --- | --- |
| Category | Technical |
| Rank | H/H. It already applies to the numbers we report, and the objective is judged on held-out data. |
| Statement | The detector was trained and scored on six labeled echograms. The test pings are the last 30% of those same six recordings, so they share the night, place and settings with the training pings, and the same held-out pings were used to pick the best training epoch. The reported scores (recall 0.72, precision 0.73) are likely higher than what we will get on recordings the model has never seen. |
| Owner | Gage Shinneman |
| Response | Mitigate. Once the AR59 labels are exported (R-8), hold out whole recordings for testing, keep a separate validation set for picking the epoch, and report scores only on the untouched recordings. |
| Trigger | Scores on held-out AR59 recordings come out well below the current numbers. |
| Contingency | Report both sets of numbers, and present the six-image results as a first estimate only. |
| Asked | Not needed. |
| Status (2026-12-06) | Open. The README already says the numbers are a first estimate. |

### R-4. AI-written code could hide mistakes

| | |
| --- | --- |
| Category | Technical |
| Rank | H/M. Counting and metrics code is on main without tests or CI. |
| Statement | The team uses AI tools to help write code, and there is still no CI and no test suite. If AI-written code with a mistake gets merged, counts and metrics could be wrong without anyone noticing. |
| Owner | Andrew Platt |
| Response | Mitigate. Set up CI with tests on small made-up data, and have a teammate review every pull request, following the rules in AGENTS.md. |
| Trigger | CI isn't running by 2027-01-12, or a pull request that changes counting or metrics needs to be merged. |
| Contingency | Stop merging changes to counting and metrics code until it has tests. |
| Asked | Not needed. |
| Status (2026-12-06) | There is no `.github/workflows/` and no test suite yet. The only automated check is `fish_stamp_sim.py --check`, and nothing runs it. Counting and metrics code was merged in PR #7. Branch protection on `main` requires a teammate's approval for every merge, which covers the review half of the response. The CI date moved from 2026-11-30 to 2027-01-12. |

### R-2. Our tracker may not beat the baseline on crossings

| | |
| --- | --- |
| Category | Technical |
| Rank | M/H. This is part of the core research question, and it is untested. |
| Statement | The project description says existing trackers often fail when fish cross or pass close together. We have a per-image detector but no tracker yet, so this is still untested. |
| Owner | Gage Shinneman |
| Response | Mitigate. Figure out the baseline first, and keep crossings and dense cases as their own test set so we can see early where the model wins or loses. |
| Trigger | The first model scores no better than the baseline on the crossing test set. |
| Contingency | Report where it fails and narrow the claim to the densities where it does better. |
| Asked | Not needed. |
| Status (2026-12-06) | Baseline done. `baseline_threshold.py` found 5% to 34% of labeled fish per image, and YOLO11n found 72%. The detector's duplicate removal can still merge fish that overlap, and about 3% of labeled fish sit inside another labeled fish. Not done: the crossing test set and any tracking across pings. |

### R-3. Teammates may label the same fish differently

| | |
| --- | --- |
| Category | Technical |
| Rank | M/H. Several people are labeling AR59 echograms in Roboflow, and there is no labeling guide in the repo. |
| Statement | We label fish ourselves with bounding boxes for the detector. If teammates box the same fish differently (where a trace starts and ends, whether a crossing is one fish or two, whether faint traces count), the evaluation numbers will measure our disagreement instead of the model. |
| Owner | Carter Deal |
| Response | Mitigate. Write a short labeling guide, have everyone label the same small sample first, and compare the results before labeling the rest. |
| Trigger | Two labelers disagree on more than 1 in 10 boxes in the shared sample. |
| Contingency | Revise the guide and relabel the sample before going further. |
| Asked | Not needed. |
| Status (2026-12-06) | A couple hundred AR59 echograms are labeled. There is no labeling guide yet. Labelers have looked over each other's labels, but there was no formal shared sample, so disagreement hasn't been measured against the trigger. |

### R-8. Our AR59 labels only exist in Roboflow

| | |
| --- | --- |
| Category | Technical |
| Rank | M/H. Most of our labeling work is in one outside tool, and none of the pipeline can use it yet. |
| Statement | The AR59 labels are stored in Roboflow and have not been exported to the repo. They are pixel positions on images rendered by `convert_nc_data/convert_nc.py`, so they only line up with that exact rendering. Only 6 of the source `.nc` files are in the repo. Roboflow's YOLO export usually renames files, which `pair_labels()` in `common.py` cannot match. If the project, export or renderer settings change, the labels could be lost or stop lining up. |
| Owner | Carter Deal |
| Response | Mitigate. Export the labels in YOLO format, store them with their images (in the repo or a documented shared location), record the `convert_nc.py` settings used, and update `pair_labels()` for Roboflow names. |
| Trigger | Training on AR59 starts before the labels are exported, or `convert_nc.py` settings change after labeling. |
| Contingency | Re-render with the recorded settings and re-export from Roboflow. |
| Asked | Not needed. |
| Status (2026-12-06) | Open. Not exported yet. |

### R-9. The AR59 data is uncalibrated

| | |
| --- | --- |
| Category | Technical |
| Rank | M/M. It affects every image we make from AR59, but counting works on relative brightness. |
| Statement | The AR59 `compressed_env` variable has no units attribute. All our renderers assume it is an amplitude and use `20*log10`, and `convert_nc.py` notes its output "is not calibrated Sv". `convert_nc.py` also scales each file by its own percentiles, so the same gray level can mean a different echo strength in different files. Fixed brightness cutoffs, like the 150 gray level in `baseline_threshold.py`, may not carry over between files, and we can't compare our results to calibrated Sv. |
| Owner | Gage Shinneman |
| Response | Mitigate. Ask the data provider what `compressed_env` is and whether calibration values exist, and check counts for differences between files. |
| Trigger | Counts change a lot between neighboring files with similar fish, or the data provider says the values are power, not amplitude. |
| Contingency | Switch to fixed dB scaling across files, and present results as relative counts, not tied to Sv. |
| Asked | Not yet. Ask at the next partner meeting, not yet scheduled for winter term. |
| Status (2026-12-06) | Open. |

### R-5. Finals and winter break fall before the mid year checkpoint

| | |
| --- | --- |
| Category | Team |
| Rank | M/M. The dates are fixed and known ahead of time. |
| Statement | Finals week and winter break come right before the mid year checkpoint, and advisor replies may slow down over break. If work stops for those weeks, the mid year dataset and model will likely slip. |
| Owner | Marshall Arnold |
| Response | Mitigate. Plan the sprint around finals so data loading and labeling are done, and send any questions for the advisors before finals week. |
| Trigger | A question to the advisors is still open when finals week starts. |
| Contingency | Use the first week of winter term to catch up. |
| Asked | Not needed. |
| Status (2026-12-06) | Finals week has started, and no question to the advisors is waiting on an answer, so the trigger has not happened. Data loading is done and labeling is underway. The R-9 and R-10 questions have not been asked yet and are planned for the next partner meeting. |

### R-6. We may need more computing power than our laptops

| | |
| --- | --- |
| Category | Technical |
| Rank | L/M. Training on the current data is fast, but the AR59 training set will be much larger. |
| Statement | If training on the AR59 labels needs more than our personal computers, we need an OSU HPC account, which may take time to get. |
| Owner | Gage Shinneman |
| Response | Accept, because the first test was cheap. Time a training run again once the AR59 labels are exported. |
| Trigger | A training run takes more than a few hours on a laptop. |
| Contingency | Request an OSU HPC account and train on a smaller sample until it comes through. |
| Asked | Not needed yet. |
| Status (2026-12-06) | Timed on a laptop CPU: YOLO11n trained for 80 epochs in about 3 minutes, and YOLO11s in about 6 minutes, on the six-image dataset. Not timed yet: training on the AR59 labels, or a full end-to-end run on AR59 data. That timing waits until the AR59 labels are exported (R-8). |

### R-10. Ultralytics YOLO is licensed AGPL-3.0

| | |
| --- | --- |
| Category | Business |
| Rank | L/M. It only matters if our code is shared outside the team, but it would be hard to swap the detector late. |
| Statement | Our detector is built on the `ultralytics` package (8.4.203 when checked), which is licensed AGPL-3.0. If OSU or PNNL want to reuse or share our code, or run it as a service, the AGPL requires the full source to be shared under the same license, unless they buy an Ultralytics commercial license. |
| Owner | Marshall Arnold |
| Response | Mitigate. Ask the partners how they plan to use the code, and note the license in the README. |
| Trigger | A partner says they need to use the code in a closed or commercial setting. |
| Contingency | Replace YOLO with a detector under a permissive license (for example a torchvision model) before handoff. |
| Asked | Not yet. Ask at the next partner meeting, not yet scheduled for winter term. |
| Status (2026-12-06) | Open. |

## Outside prerequisites

Each of these waits on someone outside the team. Until someone asks, a row has a start-by date. Once asked, the date is replaced with who asked, who they asked, and when.

| Prerequisite | Waits on | Owner | Asked, or start by | Status |
| --- | --- | --- | --- | --- |
| Advisor input on which dataset fits best (R-1) | Advisors (Lavery, Daly, Lalo) | Marshall Arnold | Done | Done. We are using the AR59_2 Phase4 data. |
| OSU HPC account, if R-6 says we need one | OSU HPC | Gage Shinneman | Start once a training run on the AR59 labels takes more than a few hours | Not needed yet |
| What `compressed_env` is and whether calibration values exist (R-9) | Data provider | Gage Shinneman | Ask at the next partner meeting, not yet scheduled for winter term | Not asked |
| How the partners plan to use and share our code (R-10) | Partners at OSU and PNNL | Marshall Arnold | Ask at the next partner meeting, not yet scheduled for winter term | Not asked |

## Closed

- Team repository. The team created it.
- Partner data rules. The partners have no rules on storing or sharing the data.
- R-1. We haven't secured the dataset we will build on. Closed 2026-12-06. We chose the AR59_2 Phase4 broadband netCDF recordings, which were added to the repo in PR #11 and PR #12 (2026-11-22), and have labeled a couple hundred AR59 echograms. The Forland contingency was not needed.
