# KM3NeT/ORCA6 433 kton-year oscillation data — OSCAR example

> **Unofficial example.** Conversion of the KM3NeT ORCA6 open-data release
> (`ORCA6_433kton_v_0_5.root`) into OSCAR 0.1, made to test the format.
> Not endorsed by the KM3NeT collaboration.

## Overview

ORCA6 is the six-detection-unit configuration of KM3NeT/ORCA. The
high-purity atmospheric-neutrino sample corresponds to 433 kton-years and
contains 5828 events, analysed in reconstructed energy and cosine zenith in
three event classes (arXiv:2408.07015). This release provides the observed
counts, the atmospheric-muon background, a binned detector response from true
to reconstructed space for CC and NC interactions, and the official χ²
landscapes in (θ₂₃, Δm²₃₁).

## Contents

All objects are in `orca6_433kton.h5`, produced by the converter in [`converters/`](../../converters/).

| Object | Description |
|---|---|
| `/axes/*` | true and reco binnings; class, channel and interaction categories; χ² grid points |
| `/observed` | observed events in all reco bins |
| `/background/atm_muons` | expected atmospheric-muon background |
| `/response` | response declaration (`binned_matrix`, input: flux) |
| `/response/matrix` | sparse response over true E, true cos zenith, reco E, reco cos zenith, class and channel |
| `/masks/analysis` | reco bins used in the official fit |
| `/masks/he_norm_region` | true-space region of the high-energy normalisation systematic |
| `/chi2/NO`, `/chi2/IO` | official χ² landscapes |
| `/best_fit/NO/*` | best-fit point and minimum χ², normal ordering |
| `/exposure/exposure` | exposure |

## Usage

- **Expected neutrino events** per reco bin:

  ```
  N_reco = Σ_true Σ_channel R[true, reco, channel] · Φ_channel(true)
  ```

  where Φ_channel is the oscillated, azimuth-averaged atmospheric flux of the
  channel's final species, summed over lumped species (e.g. for
  `NC:nue+numu+nutau` the sum of the three oscillated neutrino fluxes). It is
  evaluated in each true bin, in the `input_unit` of `/response`. Add
  `/background/atm_muons` for the total expectation.
- **Fit region.** Only bins with `/masks/analysis` = 1 enter the official fit.
- **Systematics** of the official analysis (arXiv:2408.07015) are not part of
  this release as data:
  - overall, HPT, shower and muon normalisations;
  - an energy scale;
  - a high-energy normalisation acting on `/masks/he_norm_region`;
  - atmospheric-flux and cross-section uncertainties.
- **Test statistic.** Binned Poisson log-likelihood. The χ² landscapes are
  profiled over all other parameters.
- **MC statistics.** `uncertainties/mc_stat` gives the sum of squared weights
  per entry.

## Conventions

- `/axes/class` codes 1, 2, 3 are the `AnaClass` values of the original release.
- Sparse indices are 0-based. The original release used 1-based ROOT bin numbers.

## Known issues

- **Inferred response unit and content.** These are flagged as `inferred` on
  `/response` (`includes`, `input_unit`) and on `/response/matrix` (`unit`).
  The original release does not state the unit of its weights. Unit,
  `includes` and input unit are inferred from how the weights reproduce the
  published event counts in Newtrinos.jl, multiplied by an HKKM flux table in
  m⁻² s⁻¹ sr⁻¹ GeV⁻¹.
- **Inferred NC interpretation** (`inferred = ["labels"]` on `/axes/channel`).
  In the original release the NC rows carry Pdg ±14 only. They are
  interpreted as the flavour-blind NC response of all active flavours and
  labelled `NC:nue+numu+nutau` and `NC:nuebar+numubar+nutaubar`.
- **Inferred MC-statistics meaning** (`inferred = ["representation"]` on the
  `mc_stat` entries). Column `WE` is taken to be the sum of squared weights;
  for single-event entries it equals W².
- **Analysis mask not in the release.** `/masks/analysis` and
  `/masks/he_norm_region` were reconstructed from the paper (`origin = "derived"`).
  All 5828 observed events lie inside `/masks/analysis`.
- **χ² files differ in layout.**
  - The first data row of `chi2_landscape_NO.csv` is the best-fit point, not
    a grid point; `chi2_landscape_IO.csv` has no such row.
  - The IO file lacks 3 of the 41 × 50 grid points, stored as NaN.
  - θ₂₃ is in degrees in both files.
- **Inconsistent bin centres.** The `TAxis` objects give arithmetic centres,
  while the `*_bin_center` columns use geometric centres. Only edges are kept.
- **Unresolvable DOI.** The KM3NeT open-data portal registers this data
  set under `doi:10.5072/FK2/Y0UXVW`, which uses the DataCite test prefix and
  does not resolve. `/provenance` therefore records the portal URL.

## References

- KM3NeT Collaboration, *Measurement of neutrino oscillation parameters with
  the first six detection units of KM3NeT/ORCA*, JHEP 10 (2024) 206,
  arXiv:2408.07015.
- KM3NeT Collaboration, *Oscillation Analysis ORCA433kt-y / ORCA 6*, KM3NeT
  open data portal,
  https://opendata.km3net.de/dataset.xhtml?persistentId=doi:10.5072/FK2/Y0UXVW
- Newtrinos.jl implementation: `src/experiments/km3net/orca6_433kton/`.

## License and provenance

Prepared by the OSCAR reference converters (`converters/convert_orca6.py`).
This is **not** an official KM3NeT release. Licence: **CC BY 4.0**, as for
the source. Sources (`/provenance/sources`):

| Source | Role | Licence | Rights holder |
|---|---|---|---|
| KM3NeT open data, *Oscillation Analysis ORCA433kt-y / ORCA 6*, file v0.5 | data | CC BY 4.0 | KM3NeT Collaboration |
| JHEP 10 (2024) 206, doi:10.1007/JHEP10(2024)206 | reference (analysis masks, exposure) | CC BY 4.0 | KM3NeT Collaboration |

As requested by KM3NeT, cite KM3NeT Collaboration, JHEP 10 (2024) 206,
arXiv:2408.07015.

**Modifications** with respect to the source:
- converted from ROOT/CSV to OSCAR HDF5;
- bin indices changed from 1-based to 0-based;
- redundant bin-centre columns dropped;
- CC and NC entries regrouped onto one channel axis;
- analysis masks and best-fit values added;
- the two χ² files brought to a common grid layout (missing IO points stored
  as NaN).

## Changelog

- 0.1-example (2026-12-03): first conversion to OSCAR 0.1.
