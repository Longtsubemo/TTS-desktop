# Local proof-of-concept model files

Candidate files selected for local evaluation:

- `kokoro-v1.0.onnx` — 326 MB, full precision English model.
- `voices-v1.0.bin` — 28 MB, voice embeddings published for the v1.0 model.
- Source release: [`model-files-v1.1`](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.1), release commit `b85309f`.
- Asset URLs:
  - `https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/kokoro-v1.0.onnx`
  - `https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/voices-v1.0.bin`

## Redistribution research (2026-10-15)

The upstream `hexgrad/Kokoro-82M` Hugging Face repository is marked Apache-2.0. The individual `voices/*.pt` tensors are published within that repository, and its official `VOICES.md` lists hashes and voice metadata. The Kokoro-ONNX release identifies `voices-v1.0.bin` as the 54-voice v1.0 pack; its `fetch_voices.py` documents converting the Hugging Face voice tensors into a single NumPy archive. The Kokoro-ONNX README separately states that the Kokoro model is Apache-2.0 and its own wrapper code is MIT.

**Assessment:** available evidence supports commercial redistribution of these English voice tensors and their converted archive under Apache-2.0, provided we include the license and required notices. The local `voices-v1.0.bin` is the 28 MB upstream release asset (local SHA-256 recorded below); no separate restriction or non-commercial term was found for the converted pack. This is a reasoned license reading, not a legal opinion or a warranty from the model authors.

The remaining caveat is distinct from the file-copy license: public upstream documentation does not identify the source speaker or document a performer release for each English voice. The model card describes the training corpus as permissive/non-copyrighted and identifies two CC BY training sources, but that does not independently establish publicity, privacy, or voice-likeness permissions for every generated voice. Before a paid release, request written confirmation from the Kokoro maintainers about English voice-source provenance and commercial synthetic-voice use. Keep the product's Apache attribution, the model-card training-source acknowledgements, and a link to the exact pinned model and voice-pack revisions.

The official voice table lists explicit CC BY source recordings for three Japanese voices and French `ff_siwis`; the app currently exposes only American and British English voices. The model card separately discloses Koniwa `tnc` (<1 hour, CC BY 3.0) and SIWIS (<11 hours, CC BY 4.0) as training data for v1.0. Retain those disclosures in the distribution notices, and reassess if languages or voice IDs are added.

References: [Kokoro-82M model card](https://huggingface.co/hexgrad/Kokoro-82M), [official voice files](https://huggingface.co/hexgrad/Kokoro-82M/tree/main/voices), [voice source table](https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md), [Kokoro-ONNX voice conversion script](https://github.com/thewh1teagle/kokoro-onnx/blob/main/scripts/fetch_voices.py), [Kokoro-ONNX README](https://github.com/thewh1teagle/kokoro-onnx/blob/main/README.md), [pinned model-files-v1.1 release](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.1), and the [Apache-2.0 license](https://www.apache.org/licenses/LICENSE-2.0.html).

The local SHA-256 hashes for this proof-of-concept download are recorded in [`SHA256SUMS.txt`](SHA256SUMS.txt). Recheck them against the selected source and retain a pinned release reference when preparing any distribution build.
