# Synthetic Defect Generation Specification — manufacturing images

## Goal

Generate metal-surface images with known, independently checkable defect instances. Output is **not** a trained detector result. The generator knows intended geometry; a separate validator checks that the geometry appears reliably in rendered pixels.

## 1. Class taxonomy and supported-source truth

| Product class | Description / mask requirement | Upstream evidence | Status until tested |
|---|---|---|---|
| `scratch` | Thin elongated surface mark; mask follows visible stroke | AutoDefect-CV describes `Scratch` | Candidate |
| `crack` | Irregular branching dark line with visible fracture-like form | AutoDefect-CV describes `Crack` | Candidate |
| `pitting` | Group of small circular/irregular recessed marks | AutoDefect-CV `Pitting/Porosity` | Candidate |
| `stain` | Irregular discoloration patch; not falsely called corrosion | AutoDefect-CV `Discoloration` | Candidate alias, manual check |
| `dent` | Coherent local deformation with highlight/shadow cues | Not established in inspected repos | **Needs explicit original generation + verification or disabled** |
| `none` | Defect-free material control | AutoDefect-CV `Defect-Free` | Candidate |

IndustrialDefectLib's method names (`nsa`, `structural`, `textural`, `blurred`, `cutpaste`, `cutpasteScar`) are **anomaly synthesis algorithms**, not these class labels.

## 2. Generation steps

1. Choose deterministic per-image seed and clean substrate: brushed steel/milled aluminum; optionally a rights-cleared real **defect-free** metal texture.
2. Generate `H×W×3` uint8 RGB image in fixed color space; store input background provenance.
3. Sample a controlled number of instances, spatial positions, dimensions, orientations, brightness and contrast; avoid overlapping unless question semantics explicitly permit it.
4. Render one defect layer and its **instance segmentation mask** at a time; combine layers into the final visible image.
5. Derive integer per-instance `bbox_xywh`, mask pixel area, centroid, normalized position bin, intended semantic class, z-order, visibility metadata.
6. Validate overlay/mask alignment and image readability with a **different code path**; reject undersized/hidden/contradictory samples.
7. Persist original RGB challenge PNG, restricted binary/instance masks PNG, annotation JSON, config, seed and hashes.
8. Generate deterministic questions only after the image passes render checks.

## 3. Images and masks

- Default smoke-test resolution: **512×512**, CPU-friendly; configurable within controlled bounds.
- Store challenge `.png` as RGB, with no hidden answer annotations printed on it.
- Store `mask.png` as binary uint8 (0 = background; 255 = defect) and, if needed, `instance_mask.png` with stable nonzero instance IDs. PNG losslessness is mandatory.
- Use nearest-neighbor resampling for masks; preserve exact image dimensions after any crop/resize/rotate.
- Store bounding boxes in absolute pixels `[x, y, width, height]`, origin top-left, half-open intervals; validate `0 <= x < width` and extent contained in image.
- If a target region is part of the question, **render that region visibly into the public challenge image**; private masks should not be needed to understand the task.
- Record image SHA-256 and mask SHA-256; store seed and renderer/dependency versions.

## 4. Controlled variation / robustness

Parameterize blur radius, additive noise, illumination, local contrast, color temperature, texture, defect visibility, scale, position, count and overlap. Ensure a generated image remains answerable; degraded images that obscure ground truth are rejected or labeled as intentionally ambiguous **and excluded** from scored tasks.

For robust comparison, generate **paired** variants from the same underlying defect scene, varying only one known condition. Keep the reference answer identical or explicitly recompute if a variation changes what is visible.

## 5. Difficulty vs question category

Difficulty must not be a cosmetic tag:

- **L1:** one clear large defect, identification or simple count.
- **L2:** clear multi-instance or simple quadrant/region relation.
- **L3:** mixed sizes, nontrivial comparison or count with mild clutter.
- **L4:** multi-step region+type/count, partially confusable classes, controlled but readable lighting.
- **L5:** compound comparison or spatial reasoning with several small but visible instances and verified distractors; no guessing from invisible pixels.

The *same question category* can occur at several levels. Reject unsupported `category × difficulty × source` combinations rather than silently downgrade.

## 6. Visual quality/rejection policy

Reject if: empty/tiny mask, mask out of bounds, large overlap undermining instance count, rendered change not discernible, bounding box inconsistent with mask, class visually implausible, clipped geometry, confusing or hidden operands, low contrast below empirically validated threshold, annotation metadata inconsistent, or human reviewers fail a sampled audit. Thresholds must be calibrated on real generated fixtures; no invented 100% guarantees.

## 7. Output contract (one image)

```text
images/<image_id>.png               # model-facing RGB image
private/masks/<image_id>.png         # restricted binary mask
private/instances/<image_id>.png     # restricted instance mask when used
private/annotations/<image_id>.json  # class, bbox, area, centroid, renderer source
manifest.json                       # seed, version, SHA-256, rejection accounting
```

Path is illustrative; storage layer may use existing run-scoped directories. Never write private mask/annotation files to a publicly served static folder.

## 8. Required unit tests

One golden fixture per class; clean control; overlapping-objects rule; invalid/empty mask; image-mask alignment after resize; wrong BGR/RGB channel order; wrong class alias; per-instance count; replay with same seed; pair variation invariant; background license audit fixture.
