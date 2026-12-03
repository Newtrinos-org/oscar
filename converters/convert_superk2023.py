"""Convert the Super-Kamiokande I-V atmospheric data release (zenodo 8401262) to OSCAR 0.1.

Usage: python -I convert_superk2023.py <source_dir> <output_h5>

<source_dir> is the release directory containing bins/ and chi2/.
"""
import sys
import os
import datetime
import numpy as np
import h5py
import uproot

STR = h5py.string_dtype("utf-8")
GZ = dict(compression="gzip", shuffle=True)


def set_attrs(obj, **kw):
    for k, v in kw.items():
        if isinstance(v, (list, tuple)) and v and isinstance(v[0], str):
            obj.attrs.create(k, np.array(v, dtype=object), dtype=STR)
        elif isinstance(v, str):
            obj.attrs.create(k, v, dtype=STR)
        else:
            obj.attrs[k] = v


def strings(g, name, values):
    return g.create_dataset(name, data=np.array(values, dtype=object), dtype=STR)


def cat_axis(f, path, labels, variable, description, **kw):
    g = f.create_group(path)
    set_attrs(g, oscar_type="axis", kind="categories", variable=variable, description=description, **kw)
    strings(g, "labels", labels)
    return g


def pts_axis(f, path, points, variable, unit, description, **kw):
    g = f.create_group(path)
    set_attrs(g, oscar_type="axis", kind="points", variable=variable, unit=unit,
              description=description, **kw)
    g.create_dataset("points", data=np.asarray(points, float))
    return path


def array(parent, name, values, axes, quantity, unit, description, **kw):
    g = parent.create_group(name)
    set_attrs(g, oscar_type="array", axes=list(axes), quantity=quantity, unit=unit,
              description=description, **kw)
    g.create_dataset("values", data=values, **GZ)
    return g


def conditions(g, scalars, inferred=None, **cat):
    c = g.create_group("conditions")
    for name, (val, unit) in scalars.items():
        set_attrs(c.create_dataset(name, data=val), unit=unit)
    set_attrs(c, **cat)
    if inferred:
        set_attrs(c, inferred=inferred)


CHANNEL_FILES = ["Nue", "NueBar", "Numu", "NumuBar", "Nutau", "NC"]
CHANNEL_LABELS = ["CC:nue", "CC:nuebar", "CC:numu", "CC:numubar", "CC:nutau+nutaubar", "NC:all"]
STAT_LABELS = ["mean", "std", "quantile:0.023", "quantile:0.159", "quantile:0.5",
               "quantile:0.841", "quantile:0.977"]
HYPOTHESES = {"NO": "normal", "IO": "inverted", "NoOsc": "unoscillated"}


def read_mc(bins, hyp, name):
    a = np.loadtxt(os.path.join(bins, HYPOTHESES[hyp], f"sk_2023_MC{name}{hyp}.txt"), comments="#")
    assert a.shape == (930, 15)
    return a[:, 0], a[:, 1:8], a[:, 8:15]  # counts, energy stats, cosz stats


def read_chi2(fname):
    a = np.loadtxt(fname, comments="#")
    ax = [np.unique(a[:, i]) for i in range(4)]
    grid = np.full([len(x) for x in ax], np.nan)
    grid[tuple(np.searchsorted(ax[i], a[:, i]) for i in range(4))] = a[:, 4]
    assert not np.isnan(grid).any()
    return ax, grid


def main(src, out):
    bins = os.path.join(src, "bins")
    rows = [l.split() for l in open(os.path.join(bins, "sk_2023_BinInfo.txt")) if not l.startswith("#")]
    names = [r[0] for r in rows]
    lp_lo, lp_hi, cz_lo, cz_hi = (np.array([float(r[i]) for r in rows]) for i in (1, 2, 3, 4))
    assert len(rows) == 930

    # Three rows have CosZ_hi < CosZ_lo: the upper edge wrapped around to -1. Corrected to the
    # adjacent bin edge (0 for the up-going upmu samples, 1 otherwise), as in Newtrinos.jl.
    bad = np.where(cz_lo >= cz_hi)[0]
    assert len(bad) == 3
    for i in bad:
        cz_hi[i] = 0.0 if "upmu" in names[i] else 1.0

    samples = list(dict.fromkeys(names))
    sample_idx = np.array([samples.index(n) for n in names])
    data = np.loadtxt(os.path.join(bins, "sk_2023_Data.txt"), comments="#")

    with h5py.File(out, "w") as f:
        set_attrs(f, oscar_version="0.1", oscar_primary=1, experiment="Super-Kamiokande",
                  analysis="SK I-V atmospheric neutrino oscillations with neutron tagging",
                  title="Super-Kamiokande I-V atmospheric neutrino data, 484.2 kton-years",
                  release_version="0.1-example", license="NOASSERTION",
                  references=["arXiv:2311.05105"], created=datetime.date.today().isoformat(),
                  x_source_doi="doi:10.5281/zenodo.8401262")

        # ---------------------------------------------------------------- axes
        cat_axis(f, "/axes/sample", samples, "sample",
                 "Analysis sample; the prefix gives the SK phases included")
        b = f.create_group("/axes/analysis_bin")
        set_attrs(b, oscar_type="axis", kind="bin_list", variable="analysis_bin",
                  description="The 930 analysis bins, each a (momentum, cos zenith) cell of one sample",
                  variables=["log10_p_reco", "cos_zenith_reco"], units=["MeV/c", "1"],
                  sample_axis="/axes/sample", inferred=["units", "cos_zenith_reco_hi"])
        for k, v in [("log10_p_reco_lo", lp_lo), ("log10_p_reco_hi", lp_hi),
                     ("cos_zenith_reco_lo", cz_lo), ("cos_zenith_reco_hi", cz_hi)]:
            b.create_dataset(k, data=v)
        b.create_dataset("sample", data=sample_idx.astype(np.int32))
        cat_axis(f, "/axes/channel", CHANNEL_LABELS, "channel",
                 "True neutrino interaction channel of MC events", inferred=["labels"])
        cat_axis(f, "/axes/statistic", STAT_LABELS, "statistic",
                 "Summary statistics of the true-variable distribution in a bin", inferred=["labels"])
        bin_ax, ch_ax, st_ax = "/axes/analysis_bin", "/axes/channel", "/axes/statistic"

        src_rel = "zenodo:8401262, bins/"
        array(f, "observed", data, [bin_ax], "events", "1", "Observed events per analysis bin",
              normalization="per_bin", integer=0, origin="original", source=src_rel)

        # ------------------------------------------------------------ response
        r = f.create_group("/response")
        set_attrs(r, oscar_type="response", representation="marginal_summary",
                  description="Per-bin MC event counts and marginal summary statistics of true energy and direction, per channel",
                  true_variables=["E_true", "cos_zenith_true"], reco_space=[bin_ax], channels=ch_ax,
                  components=[f"/response/{h}" for h in HYPOTHESES],
                  includes=["exposure", "target_count", "cross_section", "efficiency", "flux", "oscillation"],
                  origin="original", source=src_rel)
        for hyp in HYPOTHESES:
            g = r.create_group(hyp)
            cnt, es, cs = zip(*(read_mc(bins, hyp, c) for c in CHANNEL_FILES))
            counts = np.stack(cnt, axis=1)
            e_sum = np.stack(es, axis=1)  # (bin, channel, stat)
            c_sum = np.stack(cs, axis=1)
            tc, te, tcz = read_mc(bins, hyp, "Total")
            kw = dict(origin="original", source=src_rel)
            array(g, "counts", counts, [bin_ax, ch_ax], "events", "1",
                  "Expected MC events per bin and channel", normalization="per_bin", integer=0, **kw)
            array(g, "E_true_summary", e_sum, [bin_ax, ch_ax, st_ax], "summary_statistic", "GeV",
                  "Summary statistics of true neutrino energy", inferred=["unit"], **kw)
            array(g, "cos_zenith_true_summary", c_sum, [bin_ax, ch_ax, st_ax], "summary_statistic", "1",
                  "Summary statistics of true cosine zenith", **kw)
            array(g, "counts_total", tc, [bin_ax], "events", "1",
                  "Expected MC events per bin, all channels", normalization="per_bin", integer=0, **kw)
            array(g, "E_true_summary_total", te, [bin_ax, st_ax], "summary_statistic", "GeV",
                  "Summary statistics of true neutrino energy, all channels", inferred=["unit"], **kw)
            array(g, "cos_zenith_true_summary_total", tcz, [bin_ax, st_ax], "summary_statistic", "1",
                  "Summary statistics of true cosine zenith, all channels", **kw)
        # Best-fit points: the release only says "best fit"; values taken from the
        # theta13-free chi2 tables, as in Newtrinos.jl.
        conditions(r["NO"], {"dm2_32": (2.4e-3, "eV2"), "sin2_theta23": (0.45, "1"),
                             "sin2_theta13": (0.02, "1"), "delta_cp": (4.3982, "rad")},
                   inferred=["dm2_32", "sin2_theta23", "sin2_theta13", "delta_cp"],
                   mass_ordering="normal")
        conditions(r["IO"], {"abs_dm2_31": (2.4e-3, "eV2"), "sin2_theta23": (0.475, "1"),
                             "sin2_theta13": (0.01, "1"), "delta_cp": (4.3982, "rad")},
                   inferred=["abs_dm2_31", "sin2_theta23", "sin2_theta13", "delta_cp"],
                   mass_ordering="inverted")
        conditions(r["NoOsc"], {}, oscillation="none")

        # ---------------------------------------------------------------- chi2
        c2 = os.path.join(src, "chi2")
        for ana, fn13 in [("theta13_free", "q13-free"), ("theta13_constrained", "q13-constrained")]:
            for mo, order in [("NO", "normal"), ("IO", "inverted")]:
                ax, grid = read_chi2(os.path.join(c2, f"sk_2023_{fn13}_{mo.lower()}.txt"))
                dm_var = "dm2_32" if mo == "NO" else "abs_dm2_31"
                base = f"/axes/chi2_{ana}_{mo}"
                a_dm = pts_axis(f, f"{base}/dm2", ax[0], dm_var, "eV2", "Grid points", inferred=["variable"])
                a_s23 = pts_axis(f, f"{base}/sin2_theta23", ax[1], "sin2_theta23", "1", "Grid points")
                a_dcp = pts_axis(f, f"{base}/delta_cp", ax[2], "delta_cp", "rad", "Grid points",
                                 range="[0,2pi)")
                axes = [a_dm, a_s23, a_dcp]
                scal = {}
                if len(ax[3]) == 1:
                    grid = grid[..., 0]
                    scal["sin2_theta13"] = (float(ax[3][0]), "1")
                else:
                    axes.append(pts_axis(f, f"{base}/sin2_theta13", ax[3], "sin2_theta13", "1", "Grid points"))
                g = array(f.require_group(f"/chi2/{ana}"), mo, grid, axes, "delta_chi2", "1",
                          f"Official Delta chi2 grid, {ana.replace('_', ' ')} analysis, {order} ordering",
                          normalization="point", origin="original",
                          source=f"zenodo:8401262, chi2/sk_2023_{fn13}_{mo.lower()}.txt")
                conditions(g, scal, mass_ordering=order)

        # ------------------------------------------------------------ contours
        for ana, fn13 in [("theta13_free", "q13-free"), ("theta13_constrained", "q13-constrained")]:
            rf = uproot.open(os.path.join(c2, f"sk_{fn13}_2023.root"))
            for mo, order in [("NO", "normal"), ("IO", "inverted")]:
                for lvl in (68, 90):
                    x, y = rf[f"SK2023_{fn13}_m23_s23_{lvl}percent_{mo.lower()}"].values()
                    g = f.create_group(f"/contours/{ana}/{mo}_{lvl}")
                    set_attrs(g, oscar_type="contour", description=f"{lvl}% region, {order} ordering",
                              x_variable="sin2_theta23", y_variable="dm2_32" if mo == "NO" else "abs_dm2_31",
                              x_unit="1", y_unit="eV2", level=lvl / 100, level_type="confidence",
                              method="unspecified", closed=1, origin="original",
                              source=f"zenodo:8401262, chi2/sk_{fn13}_2023.root")
                    g.create_dataset("x", data=x)
                    g.create_dataset("y", data=y)
                    conditions(g, {}, mass_ordering=order)
                x, y = rf[f"SK2023_{fn13}_dcp_chi2_{mo.lower()}"].values()
                a = pts_axis(f, f"/axes/dcp_profile_{ana}_{mo}", x, "delta_cp", "rad", "Profile points")
                g = array(f.require_group(f"/chi2_profiles/{ana}"), f"delta_cp_{mo}", y, [a], "delta_chi2", "1",
                          f"Official Delta chi2 profile in delta_cp, {order} ordering",
                          normalization="point", origin="original",
                          source=f"zenodo:8401262, chi2/sk_{fn13}_2023.root")
                conditions(g, {}, mass_ordering=order)

        ex = f.create_group("/exposure")
        for name, val, unit, var, desc in [("exposure", 484.2e3, "ton_year", "x_exposure", "Exposure, SK I-V"),
                                           ("livetime", 6511.3, "d", "x_livetime", "Livetime, SK I-V")]:
            set_attrs(ex.create_group(name), oscar_type="value", value=val, unit=unit, variable=var,
                      description=desc, origin="original", source="arXiv:2311.05105, abstract")

    print(f"wrote {out}: 930 bins, {len(samples)} samples, data total {data.sum():.1f}, fixed rows {bad.tolist()}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
