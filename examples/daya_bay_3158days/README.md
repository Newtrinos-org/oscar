# Daya Bay 3158-day oscillation data — OSCAR example

> **Unofficial example.** This is a conversion of the public supplementary
> material of arXiv:2211.14988 into OSCAR 0.1, made to test the format.
> It is not endorsed by the Daya Bay collaboration.

## Overview

Daya Bay measured reactor ν̄ₑ disappearance with eight antineutrino detectors
(ADs) in three experimental halls (EH1, EH2 near; EH3 far), at baselines of
0.4–1.9 km from six reactor cores. This release contains the prompt-energy
spectra of the full 3158-day nGd-capture data set per hall and data-taking
period, the expected backgrounds, a systematic correlation matrix, and the
official Δχ² surface in (sin²2θ₁₃, Δm²₃₂).

## Contents

All objects are in `dayabay_3158days.h5`, produced by the converter in [`converters/`](../../converters/).

| Object | Description |
|---|---|
| `/axes/*` | shared binnings and category lists |
| `/observed` | observed IBD candidates, backgrounds included |
| `/predicted_signal` | best-fit predicted signal, backgrounds subtracted |
| `/background/total`, `/background/components` | expected backgrounds, total and per source |
| `/correlation` | systematic correlation matrix with relative diagonal uncertainties |
| `/delta_chi2` | official Δχ² surface |
| `/best_fit/*` | published best-fit values |
| `/detectors/*` | per-AD target mass, efficiency, hall, active periods, baselines to each core |

## Usage

- **Periods.** The 6AD, 8AD and 7AD periods ran from Dec 2011 to Jul 2012,
  Oct 2012 to Dec 2016, and Jan 2017 to Dec 2020. Spectra are summed over the
  ADs of a hall that were active in the period (`/detectors/active`).
- **Expected counts** with backgrounds are `/predicted_signal` +
  `/background/total`, valid at the parameter point in
  `/predicted_signal/conditions`.
- **Antineutrino energy.** To a good approximation E_ν ≈ E_prompt + 0.78 MeV.
- **Covariance from the correlation matrix.** With σ = `/correlation/diag_uncertainty`
  and N the expected spectrum on the matrix's own binning,
  `V_ij = C_ij · σ_i · σ_j · N_i · N_j`. The matrix is binned in antineutrino
  energy, not in prompt energy (see Known issues).
- **Rate per AD.** The expected signal of an AD scales with
  `/detectors/target_mass` × `/detectors/efficiency` × Σ_cores P_core / L²,
  with L from `/detectors/baseline`.
- **Official fit.** The collaboration's χ² used relative near/far comparisons
  and a full covariance of reactor, detector and background uncertainties,
  which is not part of this release.

## Conventions

- Background source labels (`/axes/background_source`) follow the column
  names of the original files: accidentals, ¹³C(α,n)¹⁶O, AmC, ⁹Li/⁸He,
  fast neutrons with muon-x.

## Known issues

- **Non-integer observed counts.** The original release gives non-integer
  values for observed events and does not explain why.
- **Best-fit point not in the supplementary files.** The parameter point of
  `/predicted_signal` and the `/best_fit` values are from the paper abstract.
- **Correlation matrix from another publication.** `/correlation` comes from
  arXiv:1607.05378 and is binned in antineutrino energy (1.8–12 MeV). Using it
  with the prompt-energy spectra of this release requires a mapping that the
  original material does not provide.
- **Rounding.** `/correlation` is stored exactly as published and is not
  perfectly symmetric (max |C − Cᵀ| = 5×10⁻⁶). The background components sum
  to `/background/total` within 0.02 events.
- **Detector constants.** `/detectors/*` are not in the supplementary files.
  They were transcribed from the paper.

## References

- F. P. An et al. (Daya Bay), *Precision measurement of reactor antineutrino
  oscillation at kilometer-scale baselines by Daya Bay*, PRL 130, 161802 (2023),
  arXiv:2211.14988.
- F. P. An et al. (Daya Bay), *Improved measurement of the reactor antineutrino
  flux and spectrum at Daya Bay*, Chin. Phys. C 41, 013002 (2017),
  arXiv:1607.05378 — source of the correlation matrix.
- Newtrinos.jl implementation based on these supplementary files (before Newtrinos.jl switched to the full Daya Bay data release).

## License and provenance

Prepared by the OSCAR reference converters (`converters/convert_dayabay.py`).
This is **not** an official Daya Bay release. Sources (`/provenance/sources`):

| Source | Role | Licence | Rights holder |
|---|---|---|---|
| arXiv:2211.14988, ancillary files | data | arXiv non-exclusive distribution licence 1.0 | Daya Bay Collaboration |
| arXiv:1607.05378, correlation matrix | data | not stated | Daya Bay Collaboration |
| PRL 130, 161802 (2023), doi:10.1103/PhysRevLett.130.161802 | reference (best fit, detector constants) | CC BY 4.0 | Daya Bay Collaboration |

The arXiv licence grants no redistribution rights to third parties, and the
correlation matrix states no licence. The licence of this release is
therefore `NOASSERTION`.

When using these data, cite F. P. An et al. (Daya Bay), Phys. Rev. Lett. 130,
161802 (2023) and Chin. Phys. C 41, 013002 (2017).

**Modifications** with respect to the sources:
- converted from text files to OSCAR HDF5;
- spectra regrouped into arrays over hall, period and energy;
- best-fit point and detector constants added from the paper.

## Changelog

- 0.1-example (2026-12-03): first conversion to OSCAR 0.1.
