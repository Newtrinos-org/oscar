"""Reference structural validator for OSCAR 0.1 releases.

Usage: python -I validate.py <release_dir>

Checks layout, README sections, HDF5 structure, axis references, shapes,
vocabulary and units. It only reads data; it never executes release content.
"""
import sys
import os
import re
import numpy as np
import h5py

SPEC_VERSION = "0.1"
README_SECTIONS = ["Overview", "Contents", "Usage", "Conventions", "References",
                   "License and provenance", "Changelog"]
PROV_ATTRS = ["prepared_by", "official", "modified"]
SOURCE_ATTRS = ["identifier", "title", "role", "license", "rights_holder", "citation"]
SPDX_ID = re.compile(r"^(NOASSERTION|LicenseRef-[A-Za-z0-9.\-]+|[A-Za-z0-9.\-+]+)$")
ROOT_ATTRS = ["oscar_version", "experiment", "analysis", "title", "release_version",
              "license", "references", "created"]
TYPES = {"axis", "array", "matrix", "table", "contour", "value", "response"}

VARIABLES = {
    "E_true", "E_reco", "E_prompt", "E_visible", "E_recoil", "p_reco",
    "cos_zenith_true", "cos_zenith_reco", "zenith_true", "zenith_reco", "cos_theta_lepton",
    "L", "L_over_E", "time", "pdg", "interaction", "nu_type", "flavour", "sample", "pid",
    "detector", "period", "weight", "channel", "analysis_bin", "statistic",
}
PARAMETERS = {
    "theta12", "theta13", "theta23", "sin2_theta12", "sin2_theta13", "sin2_theta23",
    "sin2_2theta12", "sin2_2theta13", "sin2_2theta23", "dm2_21", "dm2_31", "dm2_32",
    "abs_dm2_31", "abs_dm2_32", "dm2_ee", "dm2_mumu", "delta_cp", "mass_ordering",
    "m_lightest", "m_bb", "m_beta", "m2_beta", "sum_m_nu", "t_half_0vbb",
    "dm2_41", "theta14", "theta24", "theta34", "sin2_2theta_mue",
}
QUANTITIES = {
    "events", "rate", "flux", "cross_section", "efficiency", "probability", "response",
    "delta_chi2", "chi2", "log_likelihood", "delta_log_likelihood", "posterior_density",
    "mask", "bin_index", "coefficient", "energy_scale", "resolution", "summary_statistic",
}
REPRESENTATIONS = {"binned_matrix", "event_sample", "marginal_summary", "parametric",
                   "factorised", "reference_prediction"}
SPECIES = r"(nue|numu|nutau|nuebar|numubar|nutaubar|nus)"
SPECIES_SET = rf"({SPECIES}(\+{SPECIES})*|all)"
INTERACTIONS = r"(CC|NC|CC_QE|CC_RES|CC_DIS|CC_COH|CC_MEC|NC_COH|CEvNS|IBD|ES|x_\w+)"
CHANNEL_RE = re.compile(rf"^({INTERACTIONS}:({SPECIES_SET}->)?{SPECIES_SET}|bkg:\w+)$")
STATISTIC_RE = re.compile(r"^(count|mean|std|rms|median|min|max|quantile:(0(\.\d+)?|1(\.0+)?))$")
OSCILLATION_VALUES = {"none", "three_flavour"}
NORMALIZATIONS = re.compile(r"^(per_bin|density|point|density:[^,]+(,[^,]+)*)$")
MATRIX_KINDS = {"covariance", "fractional_covariance", "correlation", "inverse_covariance", "generic"}
UNC_KINDS = {"stat", "mc_stat", "syst", "total", "other"}
ORIGINS = {"original", "derived", "digitized", "simulated"}
INCLUDES = {"exposure", "target_count", "cross_section", "efficiency", "bin_width_true",
            "solid_angle", "flux", "oscillation"}
PROSE_LEN = 40  # an x_ string attribute with spaces and longer than this is treated as prose

# Unit syntax (VOUnits-like): tokens separated by space or '.', optional '/' and integer powers.
UNIT_TOKENS = {
    "1", "eV", "keV", "MeV", "GeV", "TeV", "eV2", "m", "cm", "km", "mm", "s", "ms", "us", "ns",
    "yr", "d", "h", "min", "sr", "rad", "deg", "kg", "g", "t", "W", "MW", "GW", "J", "c",
    "POT", "keVee", "keVnr", "PE", "GWh", "ton_year", "barn", "fb", "pb", "nb", "mol",
}
UNIT_RE = re.compile(r"^([A-Za-z_]+)(-?\d+)?$")


def unit_ok(u):
    if u == "1":
        return True
    for part in re.split(r"[ ./]+", u):
        if not part:
            continue
        m = UNIT_RE.match(part)
        if not m:
            return False
        base = m.group(1)
        if base not in UNIT_TOKENS and not (base + (m.group(2) or "")) in UNIT_TOKENS:
            return False
    return True


def name_ok(n, vocab):
    if n.startswith("log10_"):
        n = n[len("log10_"):]
    return n in vocab or n.startswith("x_")


def s(v):
    """Decode HDF5 string attribute values."""
    if isinstance(v, bytes):
        return v.decode()
    if isinstance(v, np.ndarray):
        return [s(x) for x in v.tolist()]
    if isinstance(v, (list, tuple)):
        return [s(x) for x in v]
    return v


def s_attr(obj, name):
    v = obj.attrs.get(name)
    return s(v) if v is not None else None


def fn_is_component(v, fn, g):
    """True if array g is listed as a component of any response object in file fn."""
    if not hasattr(v, "_components"):
        v._components = set()
        def visit(name, o):
            if isinstance(o, h5py.Group) and s_attr(o, "oscar_type") == "response":
                c = s(o.attrs.get("components", []))
                v._components.update([c] if isinstance(c, str) else c)
        v.files[fn].visititems(visit)
    return g.name in v._components


class Validator:
    def __init__(self, release):
        self.release = release
        self.errors, self.warnings = [], []
        self.files = {}

    def err(self, where, msg):
        self.errors.append(f"{where}: {msg}")

    def warn(self, where, msg):
        self.warnings.append(f"{where}: {msg}")

    # -------------------------------------------------------------- layout
    def check_layout(self):
        readme = os.path.join(self.release, "README.md")
        if not os.path.isfile(readme):
            self.err("README.md", "missing")
        else:
            heads = {l[3:].strip() for l in open(readme, encoding="utf-8") if l.startswith("## ")}
            self.readme_heads = heads
            for sec in README_SECTIONS:
                if sec not in heads:
                    self.err("README.md", f"missing section '## {sec}'")
        h5s = [f for f in os.listdir(self.release) if f.endswith((".h5", ".hdf5"))]
        if not h5s:
            self.err(self.release, "no HDF5 file")
        for fn in os.listdir(self.release):
            p = os.path.join(self.release, fn)
            if os.path.isfile(p) and (os.access(p, os.X_OK) and fn.endswith((".py", ".sh", ".jl", ".exe", ".C"))
                                      or fn.endswith((".py", ".sh", ".jl", ".exe", ".C", ".ipynb"))):
                self.err(fn, "executables/scripts are not allowed in a release")
        for fn in h5s:
            self.files[fn] = h5py.File(os.path.join(self.release, fn), "r")
        prim = [fn for fn, f in self.files.items() if f.attrs.get("oscar_primary", 0)]
        if len(self.files) > 1 and len(prim) != 1:
            self.err(self.release, "exactly one HDF5 file must set oscar_primary = 1")

    # -------------------------------------------------------------- resolve
    def resolve(self, fn, ref):
        if ":" in ref and not ref.startswith("/"):
            other, path = ref.split(":", 1)
            f = self.files.get(other)
            if f is None:
                return None
            return f.get(path)
        return self.files[fn].get(ref)

    def axis_len(self, ax):
        k = s(ax.attrs.get("kind"))
        try:
            if k == "edges":
                return len(ax["edges"]) - 1 if "edges" in ax else len(ax["lo"])
            if k == "points":
                return len(ax["points"])
            if k == "categories":
                return len(ax["labels"])
            if k == "bin_list":
                v = s(ax.attrs["variables"])
                return len(ax[f"{v[0]}_lo"])
        except (KeyError, IndexError):
            pass
        return None  # malformed axis; reported by check_axis

    # -------------------------------------------------------------- objects
    def check_filters(self, where, d):
        """Spec §4: only gzip (deflate) and shuffle are allowed."""
        allowed = {h5py.h5z.FILTER_DEFLATE, h5py.h5z.FILTER_SHUFFLE}
        plist = d.id.get_create_plist()
        for i in range(plist.get_nfilters()):
            fid = plist.get_filter(i)[0]
            if fid not in allowed:
                self.err(where, f"HDF5 filter id {fid} not allowed (only gzip and shuffle)")

    def check_metadata_text(self, where, obj):
        """Rules of spec §3.2: one-line descriptions, no prose in x_ attributes, valid 'inferred'."""
        d = obj.attrs.get("description")
        if d is not None and "\n" in s(d):
            self.err(where, "description must be a single line")
        for k, v in obj.attrs.items():
            v = s(v)
            if k.startswith("x_") and isinstance(v, str) and " " in v and len(v) > PROSE_LEN:
                self.err(where, f"attribute '{k}' holds prose; move it to the README")
        inf = obj.attrs.get("inferred")
        if inf is not None:
            inf = s(inf)
            inf = [inf] if isinstance(inf, str) else inf
            members = set(obj.attrs.keys()) | (set(obj.keys()) if isinstance(obj, h5py.Group) else set())
            for n in inf:
                if n not in members:
                    self.err(where, f"inferred names '{n}', which is not an attribute or member")
            self.any_inferred = True

    def check_provenance(self, fn, f):
        where = f"{fn}:/provenance"
        p = f.get("/provenance")
        if p is None:
            self.err(where, "missing (spec §5.1)")
            return
        for a in PROV_ATTRS:
            if a not in p.attrs:
                self.err(where, f"missing attribute '{a}'")
        srcs = p.get("sources")
        if srcs is None or len(srcs) == 0:
            self.err(where, "needs at least one entry in /provenance/sources")
            return
        data_lic = []
        for k, g in srcs.items():
            w = f"{where}/sources/{k}"
            for a in SOURCE_ATTRS:
                if a not in g.attrs:
                    self.err(w, f"missing attribute '{a}'")
            role, lic = s_attr(g, "role"), s_attr(g, "license")
            if role not in ("data", "reference"):
                self.err(w, f"role '{role}' must be 'data' or 'reference'")
            if lic is not None and not SPDX_ID.match(lic):
                self.err(w, f"license '{lic}' is not an SPDX identifier")
            if role == "data" and lic is not None:
                data_lic.append(lic)
        if not data_lic:
            self.err(where, "no source with role 'data'")
            return
        root = s_attr(f, "license")
        if any(l == "NOASSERTION" or l.startswith("LicenseRef-") for l in data_lic):
            expected = {"NOASSERTION"}
        else:
            expected = {" AND ".join(dict.fromkeys(data_lic))}
        got = " AND ".join(dict.fromkeys(x.strip() for x in (root or "").split(" AND ")))
        if got not in expected and set(got.split(" AND ")) != set(next(iter(expected)).split(" AND ")):
            self.err(f"{fn}:/", f"license '{root}' inconsistent with data sources; expected '{next(iter(expected))}'")
        self.source_ids = set(srcs.keys())

    def check_common(self, where, g):
        if "description" not in g.attrs:
            self.err(where, "missing 'description'")
        ref = g.attrs.get("source_ref")
        if ref is not None and s(ref) not in getattr(self, "source_ids", set()):
            self.err(where, f"source_ref '{s(ref)}' not in /provenance/sources")
        o = g.attrs.get("origin")
        if o is not None and s(o) not in ORIGINS:
            self.err(where, f"origin '{s(o)}' not in {sorted(ORIGINS)}")
        if o is None and s(g.attrs["oscar_type"]) not in ("axis",):
            self.warn(where, "no 'origin' (recommended)")

    def check_axis(self, where, g):
        k = s(g.attrs.get("kind"))
        var = s(g.attrs.get("variable", ""))
        if not name_ok(var, VARIABLES | PARAMETERS):
            self.err(where, f"variable '{var}' not in vocabulary and not x_-prefixed")
        self.files_for_axis = {p: g.file.get(p) for p in [s(g.attrs.get("sample_axis", ""))] if p}
        if k in ("edges", "points"):
            u = g.attrs.get("unit")
            if u is None or not unit_ok(s(u)):
                self.err(where, f"bad or missing unit '{s(u)}'")
        if k == "edges":
            if "edges" in g:
                e = g["edges"][()]
                if not np.all(np.diff(e) > 0):
                    self.err(where, "edges not strictly increasing")
            elif "lo" in g and "hi" in g:
                if not np.all(g["lo"][()] < g["hi"][()]):
                    self.err(where, "lo >= hi for some bins")
            else:
                self.err(where, "edges axis needs 'edges' or 'lo'+'hi'")
        elif k == "points":
            if "points" not in g or not np.all(np.diff(g["points"][()]) > 0):
                self.err(where, "points missing or not strictly increasing")
        elif k == "categories":
            if "labels" not in g:
                self.err(where, "categories axis needs 'labels'")
                return
            labels = s(g["labels"][()])
            if "codes" in g and len(g["codes"]) != len(labels):
                self.err(where, "codes/labels length mismatch")
            if var == "channel":
                for l in labels:
                    if not CHANNEL_RE.match(l):
                        self.err(where, f"channel label '{l}' does not follow the grammar of §9.4")
                if "codes" in g and any(("+" in l or "all" in l.split(":")[-1]) for l in labels):
                    self.err(where, "channel axis with lumped labels must not carry 'codes'")
            if var == "statistic":
                for l in labels:
                    if not STATISTIC_RE.match(l):
                        self.err(where, f"statistic label '{l}' not in §9.5")
        elif k == "bin_list":
            if var != "analysis_bin":
                self.err(where, "bin_list axis must have variable 'analysis_bin'")
            vs, us = s(g.attrs.get("variables", [])), s(g.attrs.get("units", []))
            vs = [vs] if isinstance(vs, str) else vs
            us = [us] if isinstance(us, str) else us
            if not vs or len(vs) != len(us):
                self.err(where, "bin_list needs 'variables' and 'units' of equal length")
                return
            n = None
            for v, u in zip(vs, us):
                if not name_ok(v, VARIABLES | PARAMETERS):
                    self.err(where, f"bin_list variable '{v}' not in vocabulary")
                if not unit_ok(u):
                    self.err(where, f"bad unit '{u}' for '{v}'")
                if f"{v}_lo" not in g or f"{v}_hi" not in g:
                    self.err(where, f"missing '{v}_lo'/'{v}_hi'")
                    continue
                lo, hi = g[f"{v}_lo"][()], g[f"{v}_hi"][()]
                n = len(lo) if n is None else n
                if len(lo) != n or len(hi) != n:
                    self.err(where, f"'{v}' bin arrays have inconsistent lengths")
                elif not np.all(lo < hi):
                    self.err(where, f"'{v}_lo' >= '{v}_hi' for bins {np.where(~(lo < hi))[0].tolist()[:5]}")
            if "sample" in g:
                sa = self.files_for_axis.get(s(g.attrs.get("sample_axis", "")))
                sm = g["sample"][()]
                if sa is None:
                    self.err(where, "'sample' present but 'sample_axis' does not resolve")
                elif len(sm) != n or sm.min() < 0 or sm.max() >= self.axis_len(sa):
                    self.err(where, "'sample' indices inconsistent with sample_axis")
        else:
            self.err(where, f"invalid kind '{k}'")

    def array_shape(self, fn, where, g):
        axes = s(g.attrs.get("axes", []))
        if isinstance(axes, str):
            axes = [axes]
        lens = []
        for a in axes:
            ax = self.resolve(fn, a)
            if ax is None or s(ax.attrs.get("oscar_type")) != "axis":
                self.err(where, f"axis reference '{a}' does not resolve to an axis")
                return None
            n = self.axis_len(ax)
            if n is None:
                self.err(where, f"axis '{a}' is malformed, cannot determine shape")
                return None
            lens.append(n)
        return tuple(lens)

    def check_array(self, fn, where, g):
        q = s(g.attrs.get("quantity", ""))
        if not name_ok(q, QUANTITIES):
            self.err(where, f"quantity '{q}' not in vocabulary")
        in_decl = s_attr(g.parent, "oscar_type") == "response" or fn_is_component(self, fn, g)
        if q == "response" and in_decl and "includes" in g.attrs:
            self.err(where, "'includes' is declared on the response object; do not repeat it here")
        elif q == "response" and not in_decl:
            inc = g.attrs.get("includes")
            if inc is None:
                self.err(where, "response array needs 'includes'")
            else:
                inc = s(inc)
                for n in ([inc] if isinstance(inc, str) else inc):
                    if not name_ok(n, INCLUDES):
                        self.err(where, f"includes '{n}' not in vocabulary")
        if q == "bin_index":
            t = g.attrs.get("target_axis")
            ax = self.resolve(fn, s(t)) if t is not None else None
            if ax is None or s(ax.attrs.get("oscar_type")) != "axis":
                self.err(where, "bin_index array needs 'target_axis' resolving to an axis")
        u = g.attrs.get("unit")
        if u is None or not unit_ok(s(u)):
            self.err(where, f"bad or missing unit '{s(u)}'")
        shape = self.array_shape(fn, where, g)
        if shape is None:
            return
        if s(g.attrs.get("storage", "dense")) == "sparse_coo":
            idx = g["indices"][()]
            if idx.shape[1] != len(shape) or len(g["values"]) != idx.shape[0]:
                self.err(where, "sparse indices/values shape mismatch")
            elif (idx < 0).any() or (idx >= np.array(shape)).any():
                self.err(where, "sparse index out of range")
            elif len(np.unique(idx, axis=0)) != len(idx):
                self.err(where, "duplicate sparse indices")
        else:
            if "values" not in g:
                self.err(where, "missing 'values'")
                return
            if g["values"].shape != shape:
                self.err(where, f"values shape {g['values'].shape} != axes {shape}")
        binned = any(s(self.resolve(fn, a).attrs["kind"]) == "edges" for a in s(g.attrs["axes"]))
        n = g.attrs.get("normalization")
        if n is None and binned and q not in ("mask", "bin_index", "coefficient", "efficiency", "probability"):
            self.err(where, "binned array needs 'normalization'")
        elif n is not None and not NORMALIZATIONS.match(s(n)):
            self.err(where, f"invalid normalization '{s(n)}'")
        if q == "events" and "integer" not in g.attrs:
            self.err(where, "events array needs 'integer'")
        if q == "events" and g.attrs.get("integer", 0) and "values" in g:
            v = g["values"][()]
            if not np.allclose(v, np.round(v)):
                self.err(where, "integer=1 but values are not integers")
        if "mask" in g.attrs:
            m = self.resolve(fn, s(g.attrs["mask"]))
            if m is None or m["values"].shape != shape:
                self.err(where, "mask does not resolve or has a different shape")
        if "uncertainties" in g:
            for k, e in g["uncertainties"].items():
                kind = s(e.attrs.get("kind", ""))
                if kind not in UNC_KINDS:
                    self.err(f"{where}/uncertainties/{k}", f"kind '{kind}' invalid")
                shp = e.shape if isinstance(e, h5py.Dataset) else e["lower"].shape
                if shp != g["values"].shape:
                    self.err(f"{where}/uncertainties/{k}", "shape mismatch")
        if "variations" in g:
            for k, e in g["variations"].items():
                if e.shape != g["values"].shape:
                    self.err(f"{where}/variations/{k}", "shape mismatch")
                for a in ("parameter", "shift", "shift_unit"):
                    if a not in e.attrs:
                        self.err(f"{where}/variations/{k}", f"missing '{a}'")
        self.check_conditions(where, g)

    def flat_len(self, fn, where, refs):
        n = 0
        for r in refs:
            o = self.resolve(fn, r)
            if o is None:
                self.err(where, f"reference '{r}' does not resolve")
                return None
            t = s(o.attrs.get("oscar_type"))
            if t == "axis":
                if self.axis_len(o) is None:
                    return None
                n += self.axis_len(o)
            elif t == "array":
                if "mask" in o.attrs:
                    n += int(self.resolve(fn, s(o.attrs["mask"]))["values"][()].astype(bool).sum())
                else:
                    shape = self.array_shape(fn, where, o)
                    if shape is None:
                        return None
                    n += int(np.prod(shape))
            else:
                self.err(where, f"'{r}' is a {t}, expected array or axis")
                return None
        return n

    def check_matrix(self, fn, where, g):
        if s(g.attrs.get("kind", "")) not in MATRIX_KINDS:
            self.err(where, f"kind '{s(g.attrs.get('kind'))}' invalid")
        if not unit_ok(s(g.attrs.get("unit", ""))):
            self.err(where, "bad or missing unit")
        rows = s(g.attrs.get("rows", []))
        rows = [rows] if isinstance(rows, str) else rows
        cols = s(g.attrs.get("cols", rows))
        cols = [cols] if isinstance(cols, str) else cols
        nr, nc = self.flat_len(fn, where, rows), self.flat_len(fn, where, cols)
        v = g["values"]
        if nr is not None and nc is not None and v.shape != (nr, nc):
            self.err(where, f"values shape {v.shape} != flattened ({nr}, {nc})")
        if "diag_uncertainty" in g and len(g["diag_uncertainty"]) != v.shape[0]:
            self.err(where, "diag_uncertainty length mismatch")
        if s(g.attrs["kind"]) in ("covariance", "correlation", "fractional_covariance") and v.shape[0] == v.shape[1]:
            a = v[()]
            asym = np.abs(a - a.T).max()
            if asym > 1e-6 * max(1.0, np.abs(a).max()):
                self.warn(where, f"matrix not symmetric (max |A-A^T| = {asym:.2e})")

    def check_table(self, fn, where, g):
        cols = s(g.attrs.get("columns", []))
        n = g.attrs.get("n_rows")
        for c in cols:
            if c not in g:
                self.err(where, f"column '{c}' missing")
                continue
            d = g[c]
            if d.shape != (n,):
                self.err(f"{where}/{c}", f"length {d.shape} != n_rows {n}")
            if not name_ok(s(d.attrs.get("variable", "")), VARIABLES | PARAMETERS):
                self.err(f"{where}/{c}", "variable not in vocabulary")
            if not unit_ok(s(d.attrs.get("unit", ""))):
                self.err(f"{where}/{c}", "bad or missing unit")
        if "weight_column" in g.attrs and "weight_unit_meaning" not in g.attrs:
            self.err(where, "weight_column requires weight_unit_meaning")

    def check_contour(self, fn, where, g):
        for a in ("x_variable", "y_variable", "x_unit", "y_unit", "level", "level_type", "method"):
            if a not in g.attrs:
                self.err(where, f"missing '{a}'")
        if "x" in g and "y" in g and g["x"].shape != g["y"].shape:
            self.err(where, "x/y length mismatch")
        self.check_conditions(where, g)

    def check_response(self, fn, where, g):
        rep_ = s(g.attrs.get("representation", ""))
        if not name_ok(rep_, REPRESENTATIONS):
            self.err(where, f"representation '{rep_}' unknown")
        for a in ("true_variables", "reco_space", "channels", "components", "includes"):
            if a not in g.attrs:
                self.err(where, f"missing '{a}'")
        if self.errors and self.errors[-1].startswith(where + ": missing"):
            return
        lst = lambda a: (lambda v: [v] if isinstance(v, str) else v)(s(g.attrs[a]))
        for n in lst("true_variables"):
            if not name_ok(n, VARIABLES):
                self.err(where, f"true variable '{n}' not in vocabulary")
        for n in lst("includes"):
            if not name_ok(n, INCLUDES):
                self.err(where, f"includes '{n}' not in vocabulary")
        reco = lst("reco_space")
        for r in reco:
            o = self.resolve(fn, r)
            if o is None or s(o.attrs.get("oscar_type")) != "axis":
                self.err(where, f"reco_space '{r}' is not an axis")
        ch = self.resolve(fn, s(g.attrs["channels"]))
        if ch is None or s(ch.attrs.get("variable")) != "channel":
            self.err(where, "channels must point to an axis with variable 'channel'")
        if rep_ in ("binned_matrix", "event_sample"):
            if "input_quantity" not in g.attrs or "input_unit" not in g.attrs:
                self.err(where, f"{rep_} needs 'input_quantity' and 'input_unit'")
            elif not unit_ok(s(g.attrs["input_unit"])):
                self.err(where, "bad input_unit")
        chpath = s(g.attrs["channels"])
        for c in lst("components"):
            o = self.resolve(fn, c)
            if o is None:
                self.err(where, f"component '{c}' does not resolve")
                continue
            if rep_ == "binned_matrix":
                axes = s(o.attrs.get("axes", []))
                need = set(reco) | {chpath}
                if s(o.attrs.get("oscar_type")) != "array" or not need <= set(axes):
                    self.err(where, f"binned_matrix component '{c}' must be an array over reco and channel axes")
            elif rep_ == "marginal_summary":
                if "counts" not in o:
                    self.err(where, f"component '{c}' lacks 'counts'")
                elif s(o["counts"].attrs.get("axes", [])) != reco + [chpath]:
                    self.err(where, f"'{c}/counts' axes must be reco_space + channels")
                for v in lst("true_variables"):
                    a = o.get(f"{v}_summary")
                    if a is None:
                        self.err(where, f"component '{c}' lacks '{v}_summary'")
                        continue
                    ax = s(a.attrs.get("axes", []))
                    st = self.resolve(fn, ax[-1]) if ax else None
                    if ax[:-1] != reco + [chpath] or st is None or s(st.attrs.get("variable")) != "statistic":
                        self.err(where, f"'{c}/{v}_summary' axes must be reco_space + channels + statistic")
            elif rep_ == "event_sample":
                if s(o.attrs.get("oscar_type")) != "table":
                    self.err(where, f"event_sample component '{c}' must be a table")

    def check_value(self, fn, where, g):
        if not name_ok(s(g.attrs.get("variable", "")), VARIABLES | PARAMETERS | QUANTITIES):
            self.err(where, "variable not in vocabulary")
        if not unit_ok(s(g.attrs.get("unit", ""))):
            self.err(where, "bad or missing unit")
        if "value" not in g.attrs and "limit" not in g.attrs:
            self.err(where, "needs 'value' or 'limit'")

    def check_conditions(self, where, g):
        if "conditions" not in g:
            return
        c = g["conditions"]
        osc = c.attrs.get("oscillation")
        if osc is not None and not name_ok(s(osc), OSCILLATION_VALUES):
            self.err(f"{where}/conditions", f"oscillation '{s(osc)}' invalid")
        for k, d in c.items():
            if not name_ok(k, PARAMETERS):
                self.err(f"{where}/conditions/{k}", "not a vocabulary parameter")
            if not unit_ok(s(d.attrs.get("unit", ""))):
                self.err(f"{where}/conditions/{k}", "bad or missing unit")

    def walk(self):
        for fn, f in self.files.items():
            for a in ROOT_ATTRS:
                if a not in f.attrs:
                    self.err(f"{fn}:/", f"missing root attribute '{a}'")
            if s(f.attrs.get("oscar_version", "")) != SPEC_VERSION:
                self.warn(f"{fn}:/", f"oscar_version {s(f.attrs.get('oscar_version'))} != {SPEC_VERSION}")
            counts = {}

            def visit(name, obj):
                self.check_metadata_text(f"{fn}:/{name}", obj)
                if isinstance(obj, h5py.Group) and "oscar_type" not in obj.attrs and name.split("/")[-1] != "conditions":
                    self.check_conditions(f"{fn}:/{name}", obj)  # conditions on plain groups (§7)
                if isinstance(obj, h5py.Dataset):
                    self.check_filters(f"{fn}:/{name}", obj)
                if not isinstance(obj, h5py.Group) or "oscar_type" not in obj.attrs:
                    return
                t = s(obj.attrs["oscar_type"])
                where = f"{fn}:/{name}"
                counts[t] = counts.get(t, 0) + 1
                if t not in TYPES:
                    self.err(where, f"unknown oscar_type '{t}'")
                    return
                self.check_common(where, obj)
                getattr(self, f"check_{t}")(*((where, obj) if t == "axis" else (fn, where, obj)))

            self.check_metadata_text(f"{fn}:/", f)
            self.check_provenance(fn, f)
            f.visititems(visit)
            self.counts = counts
        if getattr(self, "any_inferred", False) and "Known issues" not in getattr(self, "readme_heads", set()):
            self.err("README.md", "'inferred' attributes present but no '## Known issues' section")

    def run(self):
        self.check_layout()
        self.walk()
        for f in self.files.values():
            f.close()
        return not self.errors


def main(release):
    v = Validator(release)
    ok = v.run()
    print(f"OSCAR {SPEC_VERSION} validation of {release}")
    print("objects:", ", ".join(f"{k}={n}" for k, n in sorted(getattr(v, "counts", {}).items())))
    for w in v.warnings:
        print("  WARN ", w)
    for e in v.errors:
        print("  ERROR", e)
    print("RESULT:", "conformant" if ok else f"NOT conformant ({len(v.errors)} errors)")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main(sys.argv[1])
