# Face recognition licensing decision (1.2.0)

Status: **face recognition is disabled in the public build.** No replacement
model has verified commercial rights for both its weights and its training data,
so none is shipped.

This record separates four questions that are easy to confuse:

1. **Source-code licence:** the licence on the code that loads or trains a model.
2. **Weight licence:** the licence on the downloadable model file.
3. **Training-data terms:** restrictions on the dataset the weights were trained on.
4. **Use restrictions on the resulting weights:** whether commercial use or redistribution is allowed.

An MIT (or Apache) licence on the source code does not establish any of 2–4.
This is a record of what the primary sources say. It is not legal advice.

## 1. Models DrishtiX used

Both files are fetched by `core/recognition.py` (`_PINNED_MODELS`) and by the
installer, from the pinned URLs and SHA-256 values below. Both are now disabled in
the public build.

| File | Pinned source | SHA-256 | Role |
|---|---|---|---|
| `retinaface_mnet_v2.onnx` | github.com/yakhyo/uniface release `weights`, asset `retinaface_mv2.onnx` | `3ca44c045651cabeed1193a1fae8946ad1f3a55da8fa74b341feab5a8319f757` | Face detection (RetinaFace, MobileNet V2) |
| `adaface_ir_18.onnx` | github.com/yakhyo/adaface-onnx release `weights` | `6b6a35772fb636cdd4fa86520c1a259d0c41472a76f70f802b351837a00d9870` | Face recognition (AdaFace IR-18, 512-D embeddings) |

### RetinaFace MobileNet V2 (`retinaface_mnet_v2.onnx`)

- Source code: MIT. yakhyo/retinaface-pytorch, `LICENSE`, Copyright (c) 2024 Yakhyokhuja Valikhujaev. The README trains on WIDER FACE and cites biubug6/Pytorch_Retinaface for the original RetinaFace.
- Training data: WIDER FACE. The WIDER FACE project page (shuoyang1213.me/WIDERFACE/) states "Creative Common License (cc by-nc-nd)": non-commercial use and no derivatives.
- Weight licence: **not established.** No primary source gives a licence for the ONNX weights file. UniFace's own README says: "UniFace is MIT. Some pretrained weights are not, so check their licences before shipping commercially." Its licence-attribution page (`docs/license-attribution.md`) marks RetinaFace weights as "Unverified for the training project". That page's exporter link for the `RESNET50` family is a different weight set.
- Verdict: **not cleared** for commercial distribution or redistribution of the weights.

### AdaFace IR-18 (`adaface_ir_18.onnx`)

- Source code: MIT. mk-minchul/AdaFace `LICENSE`, Copyright (c) 2022 Minchul Kim.
- Pretrained weights, primary source (mk-minchul/AdaFace `LICENSE`): "The pretrained AdaFace models are free to use for non-commercial research. Commercial use of the models requires a license from Michigan State University." Contact: msut@msu.edu.
- The ONNX file is an export of those official PyTorch weights (yakhyo/adaface-onnx README). IR-18 is trained on WebFace4M (per the same README and UniFace's dataset page).
- Verdict: **not cleared.** Commercial use needs a licence from Michigan State University.

Earlier DrishtiX documents (NOTICE and the About dialog) called both models MIT. That
described the code, not the weights, and was misleading. It is corrected in this release.

## 2. Replacement candidates checked

For a replacement to be usable, both the file and its training data must be
clearly licensed for commercial use and redistribution.

| Candidate | Weights file licence (primary source) | Training data | Verdict |
|---|---|---|---|
| OpenCV Zoo YuNet `face_detection_yunet_2023mar.onnx` (detection) | MIT (`models/face_detection_yunet/README.md`, opencv_zoo) | WIDER FACE (YuNet.train README, BSD-3 code). WIDER FACE is non-commercial. | **Not cleared.** |
| OpenCV Zoo SFace `face_recognition_sface_2021dec.onnx` (recognition) | Apache-2.0 (opencv_zoo LICENSE) | SFace paper trains on CASIA-WebFace, VGGFace2 or MS-Celeb-1M. The OpenCV README does not state which set the shipped file uses. All three are research datasets with restrictive terms. | **Not cleared** (training data unresolved). |
| Idiap EdgeFace (recognition) | Repository BSD-3-Clause, but Idiap's XXS model card lists **CC BY-NC-SA 4.0** (non-commercial). UniFace's page notes the conflict. | WebFace4M / WebFace12M | **Not cleared** (non-commercial licence on the default model). |
| fal AuraFace-v1 (recognition) | Apache-2.0 model card | "a commercial dataset" with the sources not named | **Not cleared.** Provenance cannot be verified. |
| Idiap HyperFace-50k-StyleGAN (recognition) | MIT (model card) | Synthetic images from a StyleGAN generator. The generator's own training data is not named. | **Not cleared.** Generator provenance unverified. |
| MediaPipe BlazeFace (detection only) | Google's site content is CC BY 4.0; code samples Apache-2.0. The model-file licence was not confirmed from a primary source. | Not stated | **Not cleared.** It is detection only, so it cannot replace recognition. |
| InsightFace ArcFace / SCRFD / buffalo packs | Code MIT. Pretrained models are for non-commercial research (UniFace license page, citing insightface). | MS1MV2 / WebFace600K / WIDER FACE | **Not cleared.** |

No candidate met both conditions in the sources reviewed. This is the basis for
the decision.

## 3. Decision

- Public 1.2.0 build: **face recognition is off.** The code does not download, load
  or run any face model. The installer no longer downloads any face model. The
  About dialog, NOTICE and README state that face recognition is not in this release.
- Source runs: face code is gated by `DRISHTIX_DEV_MODELS=1`, for local testing only.
  The production executable is a frozen PyInstaller build. `core/dev_gate.py` returns
  false whenever `sys.frozen` is set, so the variable has no effect there. A regression
  test (`tests/test_face_release_gate.py`) checks this.
- Differences from 1.1.0: version 1.1.0 downloaded and ran these models. Version 1.2.0
  does not. Upgrading keeps people, labels and face records, but does not restore face
  recognition. Model files already on disk from 1.1.0 are not deleted and are not used.
- Data: nothing is deleted. Existing people, confirmed labels, face rows and
  embeddings are kept. Re-indexing does nothing when face recognition is off, so it
  cannot remove a label.
- Commercially distributable face recognition is **not achievable in this release**
  from the sources checked. Options to revisit later, each needing a decision outside
  this codebase: request a commercial licence from Michigan State University (AdaFace)
  or from InsightFace; or train a model on data whose licence allows commercial use,
  documenting that data and its terms.

## 4. Remaining uncertainty

- The weight licence for the RetinaFace ONNX file is not established by any primary
  source. Treat it as not cleared.
- The UniFace licence-attribution link (`yakhyo.github.io/uniface/license-attribution/`)
  returned a not-found page when checked. Its content was read from the repository
  (`docs/license-attribution.md`) instead.
- The training data behind OpenCV's SFace file and the HyperFace generator are not
  documented in the sources reviewed.
- biubug6/Pytorch_Retinaface: its LICENSE could not be re-fetched in this review.
- This is not legal advice. A licence decision for commercial use belongs to the
  project owner, with counsel if needed.

## Sources checked (accessed during the 1.2.0 review)

- github.com/mk-minchul/AdaFace/blob/master/LICENSE
- github.com/yakhyo/adaface-onnx (README, release `weights`)
- github.com/yakhyo/retinaface-pytorch (README, LICENSE)
- github.com/biubug6/Pytorch_Retinaface (README)
- github.com/yakhyo/uniface (README, `docs/license-attribution.md`, `docs/datasets.md`)
- shuoyang1213.me/WIDERFACE/
- github.com/opencv/opencv_zoo (face_detection_yunet and face_recognition_sface READMEs, LICENSE)
- github.com/ShiqiYu/libfacedetection.train (README)
- huggingface.co/Idiap/EdgeFace-XXS (model card, via UniFace `docs/license-attribution.md`)
- huggingface.co/fal/AuraFace-v1 (model card)
- huggingface.co/Idiap/HyperFace-50k-StyleGAN (model card)
- developers.google.com/mediapipe (site policies)
