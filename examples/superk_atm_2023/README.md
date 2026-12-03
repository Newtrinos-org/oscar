# Super-Kamiokande I-V atmospheric neutrino data — OSCAR example

> **Unofficial example.** Conversion of the Super-Kamiokande I-V atmospheric
> neutrino data release (zenodo 8401262) into OSCAR 0.1, made to test the
> format. Not endorsed by the Super-Kamiokande collaboration.

## Overview

Atmospheric neutrino data of the full pure-water Super-Kamiokande period
(SK I-V, 1996–2020, 484.2 kton-years), analysed in 930 bins of reconstructed
momentum and zenith angle across 29 samples (arXiv:2311.05105). The release
provides:
- observed counts per bin;
- for three oscillation hypotheses (NO best fit, IO best fit, no
  oscillation), Monte Carlo counts per bin and channel, together with summary
  statistics of the true neutrino energy and direction;
- the official Δχ² grids, profiles and contours.

## Contents

All objects are in `superk_atm_2023.h5`, produced by the converter in [`converters/`](../../converters/).

| Object | Description |
|---|---|
| `/axes/analysis_bin` | the 930 analysis bins (`bin_list`), with sample index and momentum / cos zenith boundaries |
| `/axes/sample`, `/axes/channel`, `/axes/statistic` | category axes |
| `/observed` | observed events per bin |
| `/response` | response declaration (`marginal_summary`) |
| `/response/{NO,IO,NoOsc}/*` | MC counts and true-variable summary statistics per bin and channel, plus totals |
| `/chi2/{theta13_free,theta13_constrained}/{NO,IO}` | official Δχ² grids |
| `/chi2_profiles/*` | official Δχ² profiles in δCP |
| `/contours/*` | official 68% and 90% regions in (sin²θ₂₃, Δm²) |
| `/exposure/*` | exposure and livetime |

## Usage

- **What the response describes.** `/response` is a `marginal_summary`. For
  each bin and channel it gives the expected MC count and the mean, standard
  deviation and five quantiles of the true neutrino energy and cos zenith of
  the MC events in that bin. Energy and direction are described separately;
  their correlation within a bin is not available.
- **Reweighting approach (as used in Newtrinos.jl).** Build an approximate
  per-bin distribution of (E_true, cos_zenith_true) from the summary
  statistics, then rescale the `NO` counts by the ratio of
  flux × P_osc × cross section at the tested parameters to that at the
  `NO` conditions. The `NoOsc` and `IO` components can be used to validate
  such an approximation.
- **Official fit.** SK used a χ² with about 190 systematic error terms,
  evaluated with per-event oscillation probabilities and per-bin systematic
  response functions. Neither is part of the release, and the release
  itself states that it is not sufficient to reproduce the official result
  exactly.
- **Δχ² grids.** The θ₁₃-free grids span (Δm², sin²θ₂₃, δCP, sin²θ₁₃). The
  θ₁₃-constrained grids fix sin²θ₁₃ (see their `conditions`).

## Conventions

- `log10_p_reco` boundaries are log₁₀ of the reconstructed momentum in MeV/c,
  as in the original `LogP` columns.
- Samples are named as in the original release. The prefix `skA-B` gives the
  SK phases included.

## Known issues

- **Malformed bins.** In the original `BinInfo`, three bins (indices 509, 519
  and 769 here) have `CosZ_hi < CosZ_lo`: the upper edge wrapped around to −1.
  They were corrected to the adjacent bin edge: 0 for the two up-going muon
  bins, 1 for the sub-GeV bin. These corrected values are why
  `cos_zenith_reco_hi` is listed in `inferred` on `/axes/analysis_bin`.
- **Units not stated.** The units of `LogP` (MeV/c) and of true energy (GeV)
  are not given in the release; they were inferred from the values.
- **Channel meaning inferred.** The original per-channel files are labelled
  Nue, NueBar, Numu, NumuBar, Nutau and NC. They are interpreted as CC
  interactions per species, CC ν_τ + ν̄_τ combined, and NC of all flavours.
- **"RMS" is a standard deviation.** The release calls the second statistic
  "RMS". In up-going muon bins it equals the spread of the quantiles (0.035)
  and not √⟨cos²θ⟩ (0.94), so it is stored as `std`.
- **Best-fit points not given.** The release says the `NO` and `IO`
  predictions are "at the best fit" without giving the values. The
  `conditions` are the minima of the θ₁₃-free χ² tables; whether SK used the
  θ₁₃-free or θ₁₃-constrained best fit is unknown.
- **Δm² definition depends on ordering.** The χ² tables are headed only
  "Delta m^2". The axis label in the release's contour macro reads
  |Δm²₃₂,₃₁|, i.e. Δm²₃₂ for NO and |Δm²₃₁| for IO, and that reading is
  adopted here.
- **χ² reference point.** The release README says Δχ² values are relative to
  the global NO best fit, but the IO tables also reach 0.
- **δCP range differs within the release.** The χ² tables use [0, 2π). The
  δCP profiles in the ROOT files run from −π to 3.32.
- **Infinite χ².** 840 entries of the θ₁₃-free NO grid are `inf` in the
  original and are kept as such.
- **Contour method not stated.** It is recorded as `method = "unspecified"`.
- **Inconsistent totals.** Per-channel MC counts do not sum exactly to the
  `Total` files (up to 1% per bin). Both are kept, as published.
- **Non-integer observed counts.** Observed counts are non-integer (total
  66002.3); the release does not explain why.
- **Duplicate files.** The files `MCTotal.txt` in the original `normal/` and
  `inverted/` directories duplicate `MCTotalNO.txt` and `MCTotalIO.txt` and
  were not converted.

## References

- Super-Kamiokande Collaboration (T. Wester et al.), *Atmospheric neutrino
  oscillation analysis with neutron tagging and an expanded fiducial volume in
  Super-Kamiokande I-V*, PRD 109, 072014 (2024), arXiv:2311.05105.
- Data release: doi:10.5281/zenodo.8401262.
- Newtrinos.jl implementation: `src/experiments/super_k/sk_atm_2023/`.

## Changelog

- 0.1-example (2026-12-03): first conversion to OSCAR 0.1.
