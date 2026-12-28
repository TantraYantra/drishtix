# Natural-language search: model evaluation (not integrated)

Status: investigated, **not integrated**. Smart Search in this release matches
filenames, people, dates, categories and media types only.

## Candidate

OpenAI CLIP ViT-B/32, quantised ONNX export (`Xenova/clip-vit-base-patch32`).

| Item | Finding |
|---|---|
| Licence | MIT (`openai/CLIP` LICENSE; the export's model card declares `mit`) |
| Training data | WIT (web image-text). Not published; its provenance cannot be audited. The maintainer must accept this before release. |
| Files | `vision_model_quantized.onnx` 89,117,001 bytes; `text_model_quantized.onnx` 64,504,507 bytes; `tokenizer.json` 2,224,119 bytes (about 156 MB total) |
| Embedding size | 512 float32 per photo and per query (2 KB per photo) |
| Inference (2 CPU threads, this PC) | image: about 92 ms per photo including decode and resize; text: about 6.6 ms per query |
| Load time | about 0.9 s for both sessions |
| Network | none at runtime once the files are pinned and downloaded; would need a pinned download with hash checks, as the face and scene models do |

## Trade-offs

- Adds about 156 MB to the download and about 0.09 s per photo to the scan.
  Rough cost for 2,000 photos: about 3 minutes extra.
- Requires a re-index of existing photos (new table or column of embeddings).
- Ranking was only spot-checked on 25 synthetic images, which is not evidence of
  real-world accuracy. A labelled set of real photos is needed.
- Decision needed: accept WIT provenance under the MIT code licence, or choose a
  model with documented training data.

## Not done

- No integration, no schema change, no download code.
- No measured recall on real photographs.
