# OSCAR — Oscillation Archival Record

OSCAR is a proposed community standard for packaging the **public data
releases of neutrino experiments**: oscillation, reactor, coherent
scattering, and summary results such as limits. Its goal is that anyone can load every number in a release
without guessing its units, binning, axis order, channel definitions or
conventions.

> **Status: draft 0.1.** The specification is under active development and may
> change incompatibly. Feedback from experiments and phenomenologists is very
> welcome. Please open an issue.

## What OSCAR is, and is not

OSCAR is a **data format**. It standardises how a release is structured and
described:

- one or more **HDF5** files holding typed objects: axes, arrays, matrices,
  tables, contours, values and response declarations, with mandatory units
  and explicit bin edges;
- a **Markdown README** that explains how the objects are used.

OSCAR deliberately does **not** encode physics models, likelihoods or analysis
code. A release contains no executables; its README may link to external
code. The line between machine-readable metadata and human documentation is
defined in [SPEC.md §3.2](SPEC.md#32-metadata-versus-readme).

Main ingredients:

| Concept | Purpose |
|---|---|
| Typed objects with units and explicit edges | no bin centres without edges, no hidden scale factors |
| Controlled vocabulary | `dm2_31` vs `dm2_32`, `cos_zenith_true` with a defined sign, `E_true` always the neutrino energy |
| Channel grammar | `CC:numu`, `NC:all`, `CC:numu->nue`, `bkg:atm_muon` |
| `conditions` | the parameter point at which a prediction or grid was computed |
| `response` declaration | how true space maps to reconstructed space (binned matrix, MC events, per-bin summary statistics, …), and what is folded in |
| Provenance | `origin` (original, derived, digitized, simulated), `source`, and `inferred` flags |

## Repository layout

| Path | Content |
|---|---|
| [`SPEC.md`](SPEC.md) | the specification |
| [`tools/validate.py`](tools/validate.py) | reference validator: checks structure, vocabulary, units and the metadata rules |
| [`converters/`](converters/) | conversions of existing public releases into OSCAR, used to test the specification |
| [`examples/`](examples/) | READMEs of the example releases produced by the converters |

The example HDF5 files are not part of this repository. They are converted
from the experiments' original public releases and can be regenerated with
the converters.

## Quick start

Requirements: Python ≥ 3.9 with `numpy` and `h5py`; `uproot` for the Super-K
converter.

Validate a release directory (a folder with `README.md` and `.h5` files):

```bash
python -I tools/validate.py path/to/release
```

Regenerate an example from the original public release:

```bash
python -I converters/convert_orca6.py <orca6_source_dir> examples/orca6_433kton/orca6_433kton.h5
python -I tools/validate.py examples/orca6_433kton
```

| Example | Original release | Response representation |
|---|---|---|
| Daya Bay 3158 days | supplementary material of arXiv:2211.14988 | none (reco-level spectra) |
| KM3NeT/ORCA6 433 kton-yr | KM3NeT open data, `ORCA6_433kton_v_0_5.root` | `binned_matrix` |
| Super-Kamiokande I-V atmospheric | doi:10.5281/zenodo.8401262 | `marginal_summary` |

The example conversions are **unofficial** and not endorsed by the
respective collaborations. Each example README lists the issues found in
the original release under "Known issues".

## Origin

OSCAR grew out of implementing many public neutrino data releases in the
global-fit framework [Newtrinos.jl](https://github.com/Newtrinos-org).
Appendix A of the specification traces every rule back to a concrete
problem encountered there. Related standards that informed the design
include GADF/VODF (gamma-ray astronomy), OGIP response files (X-ray), HS3
and pyhf (HEP statistical models), HEPData and GLoBES AEDL.

## License

- Specification and documentation (`SPEC.md`, READMEs): [CC BY 4.0](LICENSE-SPEC.md)
- Code (`tools/`, `converters/`): [MIT](LICENSE)
