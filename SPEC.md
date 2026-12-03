# OSCAR — Oscillation Archival Record

**Version 0.1 (draft, 2026-12-03)**

## 1. Purpose and scope

OSCAR standardises *how* the public data release of a neutrino experiment is
packaged and described, so that any reader can load every number in it without
guessing units, binning, axis order or conventions.

OSCAR is a **data format only**. It deliberately does **not** encode:

- physics models (oscillation, flux, cross sections, matter effects),
- statistical models or likelihoods,
- analysis recipes or executable code.

How the objects in a release are meant to be combined is described in prose in
the release's `README.md` (§3). A OSCAR release never contains executables or
scripts; the README may link to external repositories.

The key words MUST, MUST NOT, SHOULD, SHOULD NOT and MAY are to be interpreted
as in RFC 2119.

## 2. Design principles

1. **Self-describing.** Every number has a unit, every axis has edges, points or
   labels, and every array states which axis each dimension belongs to.
2. **No guessing.** Anything that was previously only stated in paper text
   (reference parameter points, exposure, masks, conventions) is stored as data.
3. **Small vocabulary.** Five object types cover all known releases.
4. **One container.** Data live in HDF5 (≥ 1.10). Documentation lives in Markdown.
5. **Provenance is explicit.** Every object says where it came from and whether
   it is original, derived, digitized or simulated.

## 3. Release layout

A release is a directory (distributed as an archive or a DOI record) containing:

```
<release>/
├── README.md          REQUIRED  human documentation and usage (§3.1)
├── <name>.h5          REQUIRED  one or more OSCAR HDF5 files
└── <other files>      OPTIONAL  e.g. paper PDFs, figures — never executables
```

A release with several HDF5 files MUST designate exactly one of them as the
**primary file** (root attribute `oscar_primary = true`). Objects in other files
are referenced from it (§6.7).

### 3.1 README.md

The README MUST be Markdown and MUST contain at least these level-2 sections:

| Section | Content |
|---|---|
| `## Overview` | experiment, analysis, data set, what the release is for |
| `## Contents` | every top-level object with a one-line description |
| `## Usage` | how the objects relate to each other and how they were used in the official analysis, including the test statistic, if any, in words or formulas |
| `## Conventions` | anything not covered by the OSCAR vocabulary |
| `## References` | papers, theses, external code repositories |
| `## License and provenance` | human-readable attribution of every source, its licence, and the list of modifications made in preparing this release (§5.1) |
| `## Changelog` | release versions and their differences |

The README MAY link to external code (e.g. a GitHub repository reproducing the
official result). Such code is not part of the release.

The README SHOULD additionally contain `## Known issues` when the release has
inconsistencies, missing information, or `inferred` attributes (§6.0).

### 3.2 Metadata versus README

**Metadata states what a number is. The README states what to do with it.**

The deciding question for every piece of information is: *would a generic
program need it to load, label or select data correctly?* If yes, it belongs in
HDF5 metadata. If it is a procedure, a formula, a rationale or a judgement, it
belongs in the README.

| Information | Location | Examples |
|---|---|---|
| Identity of numbers | metadata | unit, variable, axes and edges, channel label, `integer`, `normalization` |
| Relations between objects | metadata | `axes`, `mask`, matrix `rows`, `target_axis` of index maps |
| Circumstances | metadata | `conditions` (parameter point, mass ordering), exposure, period, detector |
| Provenance and confidence | metadata | `origin`, `source`, `inferred` |
| Classification | metadata | what is folded into a response (`includes`), uncertainty `kind` |
| Procedures | README | how to compute a prediction, apply systematics, interpolate variations; test statistic; interval method |
| Rationale and caveats | README | why a mask exists, known issues, how an inference was made |
| Context | README | physics overview, references, links to code, changelog |

Metadata may name *what* an object must be combined with (e.g. a response that
expects a flux in a stated unit); it never describes *how* that input is
computed.

The following rules apply:

1. **Metadata is complete for reading.** A program MUST be able to load and
   correctly label every number without the README.
2. **The README is complete for using.** A physicist SHOULD be able to
   reproduce the official analysis from the README and the data, ideally
   without the paper.
3. **Nothing a tool would act on lives only in the README.** For example,
   the mass ordering assumed by a χ² grid, or whether exposure is folded into a
   response, MUST be metadata.
4. **No fact is stored twice.** The README refers to objects by their path
   (e.g. `/response/cc`) instead of restating their values. The `## Contents`
   section is the exception: it is an index and MAY be generated from the
   metadata. The same holds for `## License and provenance`, which repeats
   `/provenance` in human-readable form because licences such as CC BY
   require attribution that humans can read. Where the two disagree, the metadata is authoritative.
5. **Free text in metadata is limited to `description`**, one sentence without
   line breaks. Uncertain content is flagged by the `inferred` attribute
   (§6.0) and explained in the README.

## 4. HDF5 conventions

- **Strings**: UTF-8, variable length. Attribute string arrays are allowed.
- **Booleans**: stored as `uint8` with values 0/1, attribute `dtype_hint = "bool"`.
- **Floating point**: `float64` RECOMMENDED; `float32` allowed. Missing values
  are `NaN`. Infinite bin edges (`±inf`) are allowed for over/underflow bins.
- **Indices**: all integer indices are **0-based**.
- **Dimension order**: arrays are described in HDF5 dataspace order, i.e. the
  order printed by `h5dump` / used by C, Python (h5py) and NumPy. Readers in
  column-major languages (Julia `HDF5.jl`, Fortran, MATLAB) see dimensions
  reversed and MUST reverse the `axes` list accordingly.
- **Compression**: gzip (deflate) MAY be used, optionally combined with the
  byte-shuffle filter (RECOMMENDED for floating-point data). No other filters
  are allowed, so that every standard HDF5 build can read the file.
- **Ordinary groups**: HDF5 groups without a `oscar_type` attribute are plain
  folders for organisation (e.g. `/samples/FHC/`), with no semantics.
- **Attribute names** starting with `x_` are free for experiment-specific
  extensions and MUST be ignored by generic readers. They hold values
  (numbers, identifiers, paths), never explanatory prose (§3.2, rule 5).

## 5. Root group

The root group `/` MUST carry these attributes:

| Attribute | Type | Description |
|---|---|---|
| `oscar_version` | string | `"0.1"` |
| `experiment` | string | e.g. `"Daya Bay"` |
| `analysis` | string | short analysis name |
| `title` | string | human-readable title |
| `release_version` | string | version of this release, e.g. `"1.0"` |
| `license` | string | licence of this release as an SPDX expression, e.g. `"CC-BY-4.0"` or `"CC-BY-4.0 AND CC0-1.0"`, or `"NOASSERTION"`; see §5.1 |
| `references` | string[] | DOIs or arXiv IDs of the papers, primary first |
| `created` | string | ISO 8601 date |

RECOMMENDED: `doi` (DOI of the release itself), `contact`, `oscar_primary`.

The root group MUST contain the group `/provenance` (§5.1), SHOULD contain a
group `/axes` holding shared axes (§6.1) and MAY contain `/conditions`
(release-wide conditions, §7) and `/exposure` (§8).

### 5.1 Provenance and licensing

OSCAR files are often prepared from earlier releases, possibly by people
outside the collaboration. Every file therefore records where its content
came from, under which terms, and what was changed.

The group `/provenance` carries these attributes:

| Attribute | Required | Description |
|---|---|---|
| `prepared_by` | yes | who prepared this OSCAR release: the collaboration itself, or a third party (group or project name) |
| `official` | yes | `1` if issued or endorsed by the collaboration, `0` otherwise |
| `modified` | yes | `1` if content was changed beyond format conversion (re-indexing, corrections, regrouping, added objects), `0` otherwise |
| `converter` | no | name or path of the conversion tool |
| `converter_url` | no | where the conversion tool is available |
| `converted` | no | ISO 8601 date of the conversion |

It contains one subgroup per source, `/provenance/sources/<id>`, with `<id>` a
short identifier (e.g. `zenodo_8401262`). Each source has:

| Attribute | Required | Description |
|---|---|---|
| `identifier` | yes | DOI (`doi:…`), arXiv ID (`arXiv:…`) or URL of the source |
| `title` | yes | title of the source release or publication |
| `role` | yes | `data` (content of this release was converted from it) or `reference` (only isolated values, such as a best-fit point or an exposure, were taken from it) |
| `license` | yes | licence of the source as SPDX identifier; `LicenseRef-arXiv-nonexclusive-1.0` for the arXiv default licence; `NOASSERTION` if none is stated |
| `rights_holder` | yes | e.g. `"KM3NeT Collaboration"` |
| `citation` | yes | the citation requested by the source, or a standard reference if none is requested |
| `version` | no | version of the source, as stated by it |
| `retrieved` | no | ISO 8601 date the source was obtained |
| `terms_url` | no | URL of the source's licence or terms of use |

**Licence of the release.** The root `license` MUST be the SPDX conjunction
(`AND`) of the licences of all sources with `role = data`. If any of them is
`NOASSERTION` or a `LicenseRef-`, the root `license` MUST be `NOASSERTION`. A
release can therefore never claim more permissive terms than its sources.
Terms of use beyond the licence (e.g. restrictions on combining samples) are
stated in the README.

Objects SHOULD point to their source with `source_ref` (§6.0).

## 6. Objects

An **object** is an HDF5 group with the attribute `oscar_type`. There are six
object types plus axes:

| `oscar_type` | Purpose | Typical content |
|---|---|---|
| `axis` | a binning, sampling or category list | E_reco bins, flavour labels |
| `array` | N-dimensional values over axes | data counts, MC predictions, response matrices, efficiencies, fluxes, Δχ² grids, masks |
| `matrix` | values over the flattened bins of other arrays | covariance, correlation |
| `table` | columns of equal length | MC events, data event lists |
| `contour` | one or more polygons in a 2-D plane | confidence or credible regions |
| `value` | a single number with errors or a limit | best fit, limit, exposure |
| `response` | declaration of how true-space quantities map to reconstructed space | points to the arrays/tables that hold the response (§6.8) |

### 6.0 Common attributes

Every object MUST have:

| Attribute | Description |
|---|---|
| `oscar_type` | one of the types above |
| `description` | one sentence |

and SHOULD have provenance attributes:

| Attribute | Values / description |
|---|---|
| `origin` | `original` (direct analysis output) · `derived` (computed from other objects/releases) · `digitized` (read off a figure) · `simulated` (Asimov, sensitivity study) |
| `source` | where it appears in the literature, e.g. `"arXiv:2211.14988, Fig. 3"` |
| `source_ref` | name of the entry in `/provenance/sources` it was taken from |

and MAY have:

| Attribute | Description |
|---|---|
| `inferred` | string array naming attributes or member datasets of this object whose content was **not stated** in the original material but inferred by whoever prepared the release (e.g. `["unit"]`, `["axes"]`, `["representation"]`). Each inference MUST be explained under `## Known issues` in the README. |

Attributes `oscar_type`, `description`, `origin`, `source` and `inferred` MAY
also be placed on datasets inside an object (e.g. an uncertainty entry).

### 6.1 `axis`

An axis is a group with attributes

| Attribute | Required | Description |
|---|---|---|
| `kind` | yes | `edges`, `points`, `categories` or `bin_list` |
| `variable` | yes | name from the vocabulary (§9) or `x_<custom>` |
| `unit` | yes for `edges`/`points` | unit string (§10); for `bin_list` see below |
| `label` | no | display label, e.g. LaTeX |
| `scale` | no | `linear` or `log`: how the binning was constructed |

and datasets according to `kind`:

| `kind` | Dataset(s) | Meaning |
|---|---|---|
| `edges` | `edges` (n+1, strictly increasing) | n contiguous bins. Irregular widths allowed. |
| `edges` | `lo`, `hi` (n each) *instead of* `edges` | n bins that MAY be non-contiguous or overlapping; `lo[i] < hi[i]` |
| `points` | `points` (n, strictly increasing) | n sample points of a function or grid; no bin meaning |
| `categories` | `labels` (n strings), optionally `codes` (n integers) | n discrete classes, e.g. samples, PID classes, flavours (with PDG codes as `codes`) |
| `bin_list` | see below | n multi-dimensional analysis bins that do not form a grid |

**`bin_list` axes** describe analysis bins whose boundaries differ between
samples or which do not form a regular grid (e.g. sample-dependent binning
concatenated into one list). The axis has

| Item | Description |
|---|---|
| attr `variables` | string array of the binned variables (vocabulary names) |
| attr `units` | string array of their units, same order |
| datasets `<variable>_lo`, `<variable>_hi` | n each, the bin boundaries in that variable; `lo < hi` |
| dataset `sample` | optional, n integers indexing into a `categories` axis given by attr `sample_axis` |

The `variable` attribute of a `bin_list` axis is `analysis_bin`. Bins MAY
overlap in the listed variables when they belong to different samples.

**An axis with bin centres only is not valid.** Centres MAY be added as an
extra dataset `centers` for convenience but are never authoritative.

Categories that lump several physical classes (e.g. "NC, all flavours",
"ν_τ + ν̄_τ CC") MUST list their members in an optional string-array dataset
`members` (one comma-separated string per category) or explain them in the
axis `description`.

### 6.2 `array`

An array holds values on a grid defined by axes.

| Item | Required | Description |
|---|---|---|
| dataset `values` | yes | N-dimensional array (or sparse, see below) |
| attr `axes` | yes | string array of N paths to `axis` objects, in dimension order |
| attr `quantity` | yes | what the values are, from §9.3 (e.g. `events`, `efficiency`, `delta_chi2`) |
| attr `unit` | yes | unit of the values (§10); `"1"` for dimensionless and counts |
| attr `normalization` | yes for binned quantities | `per_bin` (integrated over the bin) · `density` (per unit of every `edges` axis) · `density:<axis>[,<axis>…]` (per unit of the listed axes only) · `point` (value at the point, for `points` axes) |
| attr `integer` | yes if `quantity = events` | `1` if values are integer event counts, `0` otherwise (e.g. background-subtracted, weighted, efficiency-corrected) |
| attr `mask` | no | path to a boolean array on the same axes; bins with 0 are excluded from the official analysis |
| group `uncertainties` | no | see §6.2.1 |
| group `variations` | no | see §6.2.2 |
| group `conditions` | no | see §7 |

Axes MAY be shared between arrays. Two arrays that are binned identically
SHOULD reference the same axis objects. An array whose binning differs from
the data (e.g. a component with fewer bins) MUST use its own axes; if there is
an index mapping between them it MUST be stored as an array of
`quantity = bin_index` (§9.3), whose attribute `target_axis` gives the path of
the axis the indices point into.

**Response / migration matrices** are ordinary arrays whose axes include both
true-space and reconstructed-space variables (e.g. `E_true`, `E_reco`). They
MUST carry the attribute `includes`, a string array of what is already folded
in, from: `exposure`, `target_count`, `cross_section`, `efficiency`,
`bin_width_true`, `solid_angle`, `flux`, `oscillation`, or `x_` names. An empty
array means a pure migration probability. A response array that is a
component of a `response` object (§6.8) takes `includes` from that object
instead and MUST NOT repeat it. How the response is used belongs in the README.

**Sample-dependent binning** (each sample has its own reco binning) is stored as
one array per sample, grouped in a plain group, sharing whatever axes they can.

**Sparse storage.** Large, mostly empty arrays MAY instead be stored in COO form:

| Item | Description |
|---|---|
| attr `storage` | `"sparse_coo"` |
| dataset `indices` | integer, shape (nnz, N), 0-based bin indices per axis |
| dataset `values` | shape (nnz,) |
| attr `fill_value` | value of absent entries, normally `0` |

Duplicate index rows are not allowed. For sparse arrays, `uncertainties` and
`variations` entries have shape (nnz,) and are aligned element-by-element with
`values`.

#### 6.2.1 Uncertainties

The optional group `uncertainties` contains one entry per uncertainty source.
Each entry is either a dataset (symmetric) or a group with datasets `lower` and
`upper` (asymmetric, both given as positive magnitudes). Each MUST have the same
shape as `values` and attributes:

| Attribute | Values |
|---|---|
| `kind` | `stat` · `mc_stat` (MC statistical, √Σw²) · `syst` · `total` · `other` |
| `representation` | `absolute` (same unit as values) · `relative` (fraction of values) |
| `confidence` | coverage of the band, e.g. `0.6827` (default) |
| `description` | text |

For MC-statistical uncertainty, storing the raw sum of squared weights as an
entry with `kind = "mc_stat"` and attribute `representation = "sumw2"` is
allowed and preferred.

#### 6.2.2 Variations

The optional group `variations` holds alternative versions of `values` under
changed assumptions (e.g. ±1σ systematic shifts, templates at other parameter
points). Each entry is a dataset of the same shape as `values` with attributes

| Attribute | Description |
|---|---|
| `parameter` | name of the varied quantity (vocabulary or `x_` name) |
| `shift` | numerical shift, e.g. `+1`, `-1` |
| `shift_unit` | `sigma` or a physical unit |
| `description` | text |

OSCAR does not prescribe how variations are interpolated or combined; that
belongs in the README.

Coefficients of parameterised per-bin dependences (e.g. detector "hypersurfaces")
are stored as an array with an extra `categories` axis listing the coefficient
names (`intercept`, `slope_dom_eff`, …) and, if they depend on a physics
parameter, a `points` axis over that parameter. The functional form is described
in the README.

### 6.3 `matrix`

A matrix holds values indexed by the **flattened bins** of one or more arrays,
for example a covariance across several samples or detectors.

| Item | Required | Description |
|---|---|---|
| dataset `values` | yes | 2-D, shape (n_row, n_col) |
| attr `rows` | yes | string array of paths to arrays (or axis lists, see below) whose bins span the rows, in order |
| attr `cols` | no | same for columns; defaults to `rows` |
| attr `kind` | yes | `covariance` · `fractional_covariance` · `correlation` · `inverse_covariance` · `generic` |
| attr `unit` | yes | unit of the entries (`"1"` for correlation and fractional) |
| attr `includes` | no | string array of uncertainty kinds included, e.g. `["syst"]` or `["stat","syst"]` |
| dataset `diag_uncertainty` | no | per-bin uncertainty to turn a correlation into a covariance, with its own `representation` attribute |

**Flattening rule.** The bins of each referenced array are flattened in
HDF5 dataspace (row-major, last axis fastest) order. If the array has a `mask`,
masked-out bins are **skipped**. The flattened arrays are then concatenated in
the order listed. The total length MUST equal the matrix dimension.

If a matrix is defined on a binning that does not belong to any array in the
release (e.g. a covariance taken from an older publication), `rows` MAY instead
contain paths to `axis` objects; it is then flattened in the same way.

### 6.4 `table`

A table is a group of 1-D datasets (columns) of equal length.

| Item | Required | Description |
|---|---|---|
| attr `columns` | yes | string array of column names, in display order |
| attr `n_rows` | yes | number of rows |
| column dataset attr `variable` | yes | vocabulary name (§9) or `x_<custom>` |
| column dataset attr `unit` | yes | unit, `"1"` for dimensionless |
| column dataset attr `labels` + `codes` | for categorical columns | mapping from integer codes to labels |
| attr `weight_column` | no | name of the column holding event weights |
| attr `weight_unit_meaning` | if `weight_column` | what a weight multiplies to give an event count, e.g. `"multiply by flux [m^-2 s^-1 sr^-1 GeV^-1] and livetime [s]"` |

Typical tables: MC events (true and reco quantities, weights, reweighting
columns), unbinned data events. Binned data SHOULD be stored as arrays, not
tables.

### 6.5 `contour`

| Item | Required | Description |
|---|---|---|
| dataset `x`, `y` | yes | vertex coordinates (1-D, same length) |
| dataset `piece` | if > 1 piece | integer piece index per vertex; disconnected regions and holes are separate pieces |
| attr `x_variable`, `y_variable`, `x_unit`, `y_unit` | yes | vocabulary names and units |
| attr `level` | yes | e.g. `0.9` |
| attr `level_type` | yes | `confidence` · `credible` · `delta_chi2` |
| attr `method` | yes | text, e.g. `"Wilks, 2 dof"`, `"Feldman-Cousins"`, `"Bayesian, marginalised"` |
| attr `closed` | no | `1` (default) if the last vertex connects back to the first |
| group `conditions` | no | e.g. mass ordering, what was profiled or marginalised |

A contour SHOULD be accompanied by the underlying grid as an `array` with
`quantity = delta_chi2` (or posterior density) where available.

### 6.6 `value`

A single number. Attributes:

| Attribute | Required | Description |
|---|---|---|
| `value` | yes (unless pure limit) | central value |
| `unit` | yes | unit |
| `variable` | yes | vocabulary name: a variable, parameter (§9.2) or quantity (§9.3, e.g. `chi2` for a minimum test-statistic value) |
| `error` | no | symmetric uncertainty |
| `error_lower`, `error_upper` | no | asymmetric, positive magnitudes |
| `error_confidence` | no | coverage of the errors, default `0.6827` |
| `limit_type` | no | `upper` or `lower` |
| `limit` | if `limit_type` | the limit value |
| `limit_confidence` | if `limit_type` | e.g. `0.9` |
| `method` | no | how it was obtained |

### 6.7 Links to other files

Any path attribute (`axes`, `rows`, `mask`, …) MAY point into another HDF5 file
of the same release using the syntax `"<filename>.h5:/path/to/object"`.
HDF5 external links MAY also be used.

### 6.8 `response`

Releases describe the detector response in very different forms: binned
migration matrices, weighted Monte Carlo events, per-bin summary statistics,
parametrised resolution functions, or not at all. OSCAR does not prescribe a
form. Instead, a `response` object **declares** which form is used, what it
maps, and where the numbers are. The numbers themselves live in ordinary
arrays and tables.

| Attribute | Required | Description |
|---|---|---|
| `representation` | yes | one of the representations below, or `x_<custom>` |
| `true_variables` | yes | string array of true-space variables the response depends on, e.g. `["E_true", "cos_zenith_true"]` |
| `reco_space` | yes | string array of paths to the reconstructed-space axes (or one `bin_list` axis) |
| `channels` | yes | path to an axis with `variable = channel` (§9.4) |
| `components` | yes | string array of paths to the objects or plain groups holding the numbers |
| `includes` | yes | string array of what is folded in (§6.2): `exposure`, `target_count`, `cross_section`, `efficiency`, `bin_width_true`, `solid_angle`, `flux`, `oscillation`, or `x_` names |
| `input_quantity` | for `binned_matrix`, `event_sample` | the quantity (§9.3) the response must be multiplied by to give events, e.g. `flux` |
| `input_unit` | with `input_quantity` | its unit, e.g. `"m-2 s-1 sr-1 GeV-1"` |
| `description` | yes | one sentence |

Components MAY be children of the response group. A `conditions` group
(§7) on a component states the physics point at which it was computed.

**Representations.** Each representation fixes how its components are laid
out, so that a reader supporting the representation can load any release
using it.

| `representation` | Component layout |
|---|---|
| `binned_matrix` | one array whose axes are the `true_variables` axes, the `reco_space` axes and the channel axis, in any order; dense or sparse |
| `event_sample` | one table with a column per true variable, per reconstructed variable and a `channel` column (integer codes of the channel axis), plus `weight_column` |
| `marginal_summary` | one plain group per condition set, each containing an array `counts` with axes (reco, channel) and, for every true variable `V`, an array `V_summary` with axes (reco, channel, statistic). The statistic axis uses the labels of §9.5. Only the marginal distribution of each true variable is described, not their joint distribution. Totals over all channels MAY be added as `counts_total` and `V_summary_total`, with the channel axis dropped; since quantiles of a sum cannot be computed from per-channel quantiles, they are not redundant. |
| `parametric` | arrays holding the parameters of a named functional form; the form is defined in the README |
| `factorised` | several components (e.g. an efficiency curve and a smearing matrix) whose product is the response; the README states the product |
| `reference_prediction` | no true-space information; only reconstructed-space predictions at stated `conditions` (e.g. oscillated and unoscillated spectra) |

**Channels.** The channel axis enumerates the neutrino interaction channels
the response distinguishes, labelled with the channel grammar of §9.4, e.g.
`CC:numu` or `NC:all`. For `binned_matrix` and `event_sample`, the input of a
channel is the input quantity of its **final** species, summed over lumped
species.

## 7. Conditions

Many objects only make sense at a specific point in physics-parameter space or
under specific assumptions (a prediction "at the best fit", a contour "assuming
normal ordering"). These are stored in a `conditions` group, either on the
object itself or at `/conditions` for the whole release.

Each condition is a **scalar dataset** named after the vocabulary parameter,
with attribute `unit`, or a **string attribute** of the group for categorical
assumptions:

```
/predictions/far/conditions/
    sin2_2theta13      = 0.0851       (unit "1")
    dm2_32             = 2.466e-3     (unit "eV2")
    @mass_ordering     = "normal"
    @profiled          = ["dm2_21", "theta12"]     (string array, optional)
```

An object computed at a parameter point MUST record that point. Condition
names MUST follow the vocabulary so that, e.g., `dm2_31` and `dm2_32` can
never be confused.

A `conditions` group MAY also be placed in a plain group; it then applies to
every object inside that group. Conditions closer to an object take
precedence over outer ones.

The categorical condition `oscillation` states whether oscillations were
applied at all: `"none"` for unoscillated predictions, `"three_flavour"`
(default if absent and oscillation parameters are given), or an `x_` name.

## 8. Exposure

Exposure information (livetime, protons on target, thermal energy, target
mass, number of target protons, …) SHOULD be stored as `value` objects in
`/exposure`, possibly grouped by period, detector or sample. Arrays that
depend on a specific exposure SHOULD reference it with the attribute
`exposure` (path or list of paths).

Time-dependent quantities (reactor power histories, run periods, beam
intensity) are stored as arrays over a `time` axis.

## 9. Vocabulary

Names are case-sensitive, ASCII, `snake_case`. Names not listed here MUST be
prefixed with `x_` and explained in the object's `description` and the
README. The vocabulary is versioned with the spec and is expected to grow.

### 9.1 Variables (axes, columns)

| Name | Meaning | Typical unit |
|---|---|---|
| `E_true` | true neutrino energy | GeV, MeV |
| `E_reco` | reconstructed neutrino energy estimator | GeV, MeV |
| `E_prompt` | prompt (positron) energy, reactor IBD; state in `description` whether reconstructed or after non-linearity correction | MeV |
| `E_visible` | visible energy | MeV, keVee |
| `E_recoil` | nuclear recoil energy | keVnr |
| `p_reco` | reconstructed lepton momentum | GeV/c |
| `cos_zenith_true`, `cos_zenith_reco` | cosine of zenith angle; **−1 = up-going** (through the Earth) | 1 |
| `zenith_true`, `zenith_reco` | zenith angle; 0 = down-going | rad, deg |
| `cos_theta_lepton` | cosine of lepton angle w.r.t. beam | 1 |
| `L` | baseline | km, m |
| `L_over_E` | baseline over energy | km/GeV |
| `time` | time (absolute or relative; state reference in `description`) | s, ns, µs |
| `pdg` | PDG Monte Carlo particle code | 1 |
| `interaction` | categorical: `CC`, `NC`, or finer (`CC_QE`, `CC_RES`, `CC_DIS`, `CC_COH`, `NC_COH`, `CEvNS`, …) | — |
| `nu_type` | categorical: `nu`, `nubar` | — |
| `flavour` | categorical: `e`, `mu`, `tau`, `s` | — |
| `sample` | categorical: analysis sample / selection | — |
| `pid` | particle-ID score or class | 1 |
| `detector` | categorical: detector / hall / module | — |
| `period` | categorical: data-taking period | — |
| `weight` | event weight | see `weight_unit_meaning` |
| `channel` | categorical: interaction channel, labels per §9.4 | — |
| `analysis_bin` | index of a bin in a `bin_list` axis | — |
| `statistic` | categorical: summary statistic, labels per §9.5 | — |

**Logarithmic variables.** A variable name prefixed with `log10_` (e.g.
`log10_p_reco`) denotes the decimal logarithm of that variable expressed in
the stated `unit`; the unit refers to the argument of the logarithm, e.g.
`log10_p_reco` with unit `"MeV/c"` holds log₁₀(p / (MeV/c)).

### 9.2 Physics parameters (conditions, grids, contours, values)

| Name | Meaning | Unit |
|---|---|---|
| `theta12`, `theta13`, `theta23` | mixing angles | rad or deg |
| `sin2_theta12`, `sin2_theta13`, `sin2_theta23` | sin² of the angle | 1 |
| `sin2_2theta12`, `sin2_2theta13`, `sin2_2theta23` | sin² of twice the angle | 1 |
| `dm2_21`, `dm2_31`, `dm2_32` | Δm²_ij = m_i² − m_j² (signed) | eV2 |
| `abs_dm2_31`, `abs_dm2_32` | absolute values | eV2 |
| `dm2_ee`, `dm2_mumu` | effective splittings; definition MUST be given in README | eV2 |
| `delta_cp` | Dirac CP phase; attribute `range` = `"[-pi,pi)"` or `"[0,2pi)"` on the axis/condition | rad or deg |
| `mass_ordering` | categorical: `normal`, `inverted` | — |
| `m_lightest`, `m_bb`, `m_beta`, `m2_beta`, `sum_m_nu` | absolute-mass observables | eV, eV2 |
| `t_half_0vbb` | 0νββ half-life | yr |
| `dm2_41`, `theta14`, `theta24`, `theta34`, `sin2_2theta_mue`, … | sterile extensions | eV2, rad, 1 |

### 9.3 Quantities (`array.quantity`)

| Name | Meaning |
|---|---|
| `events` | event counts (observed or expected) |
| `rate` | events per time |
| `flux` | particle flux |
| `cross_section` | cross section |
| `efficiency` | selection efficiency, 0–1 |
| `probability` | probability or migration fraction |
| `response` | true→reco response / smearing (normalisation stated in `description`) |
| `delta_chi2`, `chi2`, `log_likelihood`, `delta_log_likelihood` | test-statistic values on a grid |
| `posterior_density` | Bayesian posterior |
| `mask` | boolean bin selection |
| `bin_index` | integer index into another axis (mapping between binnings) |
| `coefficient` | parameters of a per-bin parameterisation |
| `summary_statistic` | summary statistics of a distribution (axis `statistic`, §9.5) |
| `energy_scale`, `resolution` | detector response curves |
| `x_<custom>` | anything else |

### 9.4 Channel labels

Labels of an axis with `variable = channel` follow this grammar:

```
channel     := interaction ":" [ initial "->" ] final
             | "bkg:" name
interaction := "CC" | "NC" | "CC_QE" | "CC_RES" | "CC_DIS" | "CC_COH" | "CC_MEC"
             | "NC_COH" | "CEvNS" | "IBD" | "ES" | "x_" name
initial     := species-set
final       := species-set
species-set := species ( "+" species )* | "all"
species     := "nue" | "numu" | "nutau" | "nuebar" | "numubar" | "nutaubar" | "nus"
```

- `final` is the species that **interacted** in the detector; `initial` is its
  flavour at production. Omit `initial` when it is not distinguished (e.g.
  atmospheric neutrinos, where any produced flavour can oscillate into
  `final`).
- `+` lumps species into one channel; `all` means all six active species.
- `bkg:` labels non-neutrino backgrounds (e.g. `bkg:atm_muon`, `bkg:cosmic`,
  `bkg:accidental`).
- Species map one-to-one to PDG codes (nue 12, numu 14, nutau 16, negative
  for antineutrinos). A channel axis MAY carry `codes` only if every label is
  a single species.

Examples: `CC:numu`, `CC:nutau+nutaubar`, `NC:all`,
`NC:nue+numu+nutau`, `CC:numu->nue` (beam appearance), `CC:nue->nue`
(intrinsic beam νe), `IBD:nuebar`, `CEvNS:all`.

### 9.5 Statistic labels

Labels of an axis with `variable = statistic`:

| Label | Meaning |
|---|---|
| `count` | number of (weighted) entries |
| `mean` | arithmetic mean |
| `std` | standard deviation about the mean |
| `rms` | root mean square about zero, √⟨x²⟩ |
| `median` | 50% quantile |
| `quantile:<p>` | quantile at probability p, e.g. `quantile:0.159` |
| `min`, `max` | extremes |

Note that ROOT's `GetRMS()` returns the standard deviation, i.e. `std`.

## 10. Units

Unit strings follow the **astropy / IVOA VOUnits** syntax:
products with a space or `.`, powers as plain exponents, no `^`
(e.g. `"eV2"`, `"m-2 s-1 sr-1 GeV-1"`, `"cm2"`, `"GeV/c"`).
Dimensionless quantities and pure counts use `"1"`. The following
non-standard units are additionally allowed: `POT` (protons on target),
`keVee`, `keVnr`, `PE` (photoelectrons), `GWh`, `ton_year`.

Values MUST NOT carry hidden scale factors (e.g. "events × 10³",
"θ in units of π", or encodings like `100·(v−1)`). If an experiment's
internal parameterisation uses such encodings, the release MUST either
store physical values or define the mapping in the README.

## 11. Conformance

A release is **OSCAR-conformant** if

1. its layout follows §3, including all required README sections,
2. every HDF5 file passes the structural rules of §4–§8,
3. every name used is either in the vocabulary or prefixed `x_`,
4. every unit string parses per §10,
5. every `description` is a single line and no `x_` attribute holds prose,
6. every name listed in `inferred` exists on its object, and the README has a
   `## Known issues` section if any `inferred` attribute is present,
7. `/provenance` is complete, every `source_ref` resolves, and the root
   `license` is consistent with the licences of the data sources (§5.1).

A reference validator checking 2–7 is provided separately from this
specification; it reads data and never executes content from a release.

## Appendix A — Problems this spec addresses

Every rule above traces back to a concrete difficulty encountered when
implementing existing public releases in the global-fit framework
Newtrinos.jl:

| Difficulty encountered | Rule |
|---|---|
| Bin centres only, no edges (IceCube DeepCore 8y); edges reconstructed from guesses (KamLAND) | §6.1 edges mandatory |
| Malformed bin rows with lo > hi (Super-K BinInfo) | §6.1 strictly increasing / `lo < hi` |
| Undocumented flattening / axis order (KM3NeT ORCA6 flat arrays, MINOS flattened TMatrix) | §4 dimension order, §6.2 `axes` |
| Δm²₃₂ vs Δm²₃₁ ambiguity (Super-K χ² table, T2K plots, DeepCore contour); sin²2θ vs θ (NOvA); θ in degrees (ORCA); zenith in radians (IceCube Upgrade) | §9 vocabulary, §10 units |
| Weights in cm² vs m² between two releases of the same experiment (DeepCore) | §6.4 `weight_unit_meaning` |
| Livetime not given (DeepCore 3y); reactor powers absent (Daya Bay) | §8 exposure |
| Reference oscillation point of predictions not stated (NOvA); hardcoded from paper (T2K, Super-K, Daya Bay) | §7 conditions |
| Covariance on a different binning than the data (Daya Bay); fractional vs absolute unclear | §6.3 `rows`, `kind` |
| Components with 21 bins vs data with 23 bins and an undocumented shift (NOvA) | §6.2 `bin_index` mapping |
| Class-dependent bin truncation (ORCA), dropped bins (Super-K) only in paper text | §6.2 `mask` |
| "NC rows with PDG 14 stand for all flavours" (ORCA); NC file containing all flavours (DeepCore) | §6.1 `members` |
| Uncertainty columns shipped without meaning (DeepCore hypersurface σ, ORCA `WE`, muon errors) | §6.2.1 typed uncertainties |
| ±1σ variations mislabelled (COHERENT CsI: both "+1 sigma") | §6.2.2 `shift` |
| Magic parameter encodings (DeepCore 3y `100·(v−1)`, `v·10+25`) | §10 no hidden scale factors |
| Non-integer "observed" counts (Daya Bay) | §6.2 `integer` |
| Headerless Δχ² grids with hardcoded reshape; best-fit row mixed into grid (ORCA, KamLAND) | §6.2 arrays with `points` axes, §6.6 values |
| Contour pieces encoded in object names; contours only as raster images (NOvA, T2K) | §6.5 `piece`, numerical vertices |
| Contours of mixed statistical method (FC / Bayesian / Wilks) | §6.5 `method`, `level_type` |
| Limits stored as fake Gaussians (GERDA, KATRIN); symmetrised asymmetric errors | §6.6 `limit_type`, asymmetric errors |
| Data only in figures, had to be digitized (T2K, KamLAND, JUNO) | §6.0 `origin` (makes it visible; cannot prevent it) |
| Machine-readable metadata re-typed by hand (COHERENT LAr YAML) | single HDF5 container with attributes |
| Interpretations by the data preparer indistinguishable from documented facts (ORCA NC rows, weight units) | §6.0 `inferred` |
| Licence and terms of releases unknown or scattered (none stated for several releases; arXiv default licence; a release registered under an unresolvable test DOI) | §5.1 provenance and licensing |
| Facts a program must act on stated only in prose (exposure folded in or not; assumed mass ordering) | §3.2 rule 3, `includes`, `conditions` |
| Responses in incompatible forms: binned matrix (ORCA, MINOS), MC events (DeepCore), per-bin summary statistics (Super-K), none (NOvA, T2K) | §6.8 `response` with `representation` |
| Sample-dependent analysis binning listed bin by bin (Super-K 930 bins, NOvA "analysis bins") | §6.1 `bin_list` |
| Channel names differing per release ("Nutau", "NC", "Beam_nue", "Wrong_sign", Pdg 14 for all NC) | §9.4 channel grammar |
| "RMS" meaning standard deviation (Super-K, ROOT convention) | §9.5 statistic labels |
| Predictions "at the best fit" without the values; unoscillated predictions not marked | §7 conditions incl. `oscillation = "none"` |
| Δm² meaning Δm²₃₂ for NO but |Δm²₃₁| for IO in one table (Super-K, T2K) | §9.2 per-axis `variable` |
| ROOT/pickle/CSV mixtures requiring private conversion scripts | §3 HDF5 + Markdown only |
