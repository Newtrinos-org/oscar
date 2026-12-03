"""Convert the Daya Bay 3158-day supplementary release (arXiv:2211.14988) to OSCAR 0.1.

Usage: python -I convert_dayabay.py <source_dir> <output_h5>

The source files are the original supplementary text files plus the
correlation matrix from arXiv:1607.05378. Detector constants (target masses,
efficiencies, baselines) are not in the supplementary files; they are
transcribed here as used in Newtrinos.jl and flagged as such.
"""
import sys
import os
import datetime
import numpy as np
import h5py

STR = h5py.string_dtype("utf-8")


# ---------------------------------------------------------------- helpers
def set_attrs(obj, **kw):
    for k, v in kw.items():
        if isinstance(v, (list, tuple)) and v and isinstance(v[0], str):
            obj.attrs.create(k, np.array(v, dtype=object), dtype=STR)
        elif isinstance(v, str):
            obj.attrs.create(k, v, dtype=STR)
        else:
            obj.attrs[k] = v



def write_provenance(f, sources, modified=1):
    """Spec §5.1: /provenance with one entry per source, then link objects via source_ref."""
    p = f.create_group("/provenance")
    set_attrs(p, prepared_by="OSCAR reference converters (Newtrinos-org)", official=0, modified=modified,
              converter="converters/" + os.path.basename(__file__),
              converter_url="https://github.com/Newtrinos-org/oscar",
              converted=datetime.date.today().isoformat())
    for sid, attrs in sources.items():
        set_attrs(p.create_group(f"sources/{sid}"), **{k: v for k, v in attrs.items() if k != "match"})

    def link(name, obj):
        if isinstance(obj, h5py.Group) and "oscar_type" in obj.attrs and "source" in obj.attrs:
            src = obj.attrs["source"]
            src = src.decode() if isinstance(src, bytes) else src
            for sid, attrs in sources.items():
                if any(m in src for m in attrs["match"]):
                    set_attrs(obj, source_ref=sid)
                    break
    f.visititems(link)

def axis_edges(f, path, edges, variable, unit, description, **kw):
    g = f.create_group(path)
    set_attrs(g, oscar_type="axis", kind="edges", variable=variable, unit=unit,
              description=description, **kw)
    g.create_dataset("edges", data=np.asarray(edges, dtype=float))
    return path


def axis_points(f, path, points, variable, unit, description, **kw):
    g = f.create_group(path)
    set_attrs(g, oscar_type="axis", kind="points", variable=variable, unit=unit,
              description=description, **kw)
    g.create_dataset("points", data=np.asarray(points, dtype=float))
    return path


def axis_cat(f, path, labels, variable, description, codes=None, members=None):
    g = f.create_group(path)
    set_attrs(g, oscar_type="axis", kind="categories", variable=variable,
              description=description)
    g.create_dataset("labels", data=np.array(labels, dtype=object), dtype=STR)
    if codes is not None:
        g.create_dataset("codes", data=np.asarray(codes, dtype=np.int64))
    if members is not None:
        g.create_dataset("members", data=np.array(members, dtype=object), dtype=STR)
    return path


def array(f, path, values, axes, quantity, unit, description, **kw):
    g = f.create_group(path)
    set_attrs(g, oscar_type="array", axes=list(axes), quantity=quantity, unit=unit,
              description=description, **kw)
    g.create_dataset("values", data=values, compression="gzip", shuffle=True)
    return g


def value(f, path, val, unit, variable, description, **kw):
    g = f.create_group(path)
    set_attrs(g, oscar_type="value", value=val, unit=unit, variable=variable,
              description=description, **kw)
    return g


def conditions(g, scalars, **string_attrs):
    c = g.create_group("conditions")
    for name, (val, unit) in scalars.items():
        d = c.create_dataset(name, data=val)
        set_attrs(d, unit=unit)
    set_attrs(c, **string_attrs)


# ---------------------------------------------------------------- parsing
def read_blocks(fname):
    """Split a Daya Bay text file into numeric blocks, each preceded by a header line."""
    blocks, cur, header, title = [], None, None, None
    for line in open(fname):
        s = line.strip()
        if not s:
            continue
        if s.startswith("#"):
            txt = s.lstrip("#").strip()
            if txt.split() and txt.split()[0] == "Emin":  # column header, not "Emin:" doc line
                header = txt.split()
                cur = {"title": title, "header": header, "rows": []}
                blocks.append(cur)
            elif txt.endswith("period:"):
                title = txt[:-1]
            continue
        cur["rows"].append([float(x) for x in s.split()])
    for b in blocks:
        b["rows"] = np.array(b["rows"])
    return blocks


def main(src, out):
    halls = ["EH1", "EH2", "EH3"]
    periods = ["6AD", "8AD", "7AD"]
    period_titles = {"Six-ADs period": "6AD", "Eight-ADs period": "8AD",
                     "Seven-ADs period": "7AD"}
    bkg_cols = ["Nacc", "Nalphan", "Namc", "Nlihe", "Nfastn"]
    bkg_labels = ["accidental", "alpha_n", "AmC", "Li9_He8", "fast_neutron_muon_x"]

    # IBD spectra
    nobs = np.zeros((3, 3, 26))
    npred = np.zeros((3, 3, 26))
    edges = None
    for h, hall in enumerate(halls):
        (blk,) = read_blocks(os.path.join(src, f"DayaBay_IBDPromptSpectrum_{hall}_3158days.txt"))
        hd, r = blk["header"], blk["rows"]
        lo, hi = r[:, hd.index("Emin")], r[:, hd.index("Emax")]
        assert np.allclose(lo[1:], hi[:-1]), "prompt bins not contiguous"
        e = np.append(lo, hi[-1])
        assert edges is None or np.allclose(e, edges)
        edges = e
        for p, per in enumerate(periods):
            nobs[h, p] = r[:, hd.index(f"Nobs_{per}")]
            npred[h, p] = r[:, hd.index(f"Npred_{per}")]

    # Backgrounds
    bkg_total = np.zeros((3, 3, 26))
    bkg_comp = np.zeros((3, 3, 5, 26))
    for h, hall in enumerate(halls):
        blocks = read_blocks(os.path.join(src, f"DayaBay_BackgroundSpectrum_{hall}_3158days.txt"))
        assert len(blocks) == 3
        for blk in blocks:
            p = periods.index(period_titles[blk["title"]])
            hd, r = blk["header"], blk["rows"]
            assert np.allclose(np.append(r[:, hd.index("Emin")], r[-1, hd.index("Emax")]), edges)
            bkg_total[h, p] = r[:, hd.index("Nbkg")]
            for c, col in enumerate(bkg_cols):
                bkg_comp[h, p, c] = r[:, hd.index(col)]
    max_sum_dev = np.abs(bkg_comp.sum(axis=2) - bkg_total).max()

    # Correlation matrix (arXiv:1607.05378)
    cm_lines = open(os.path.join(src, "DayaBay_CorrMat_arXiv_1607.05378.txt")).read().split("\n")
    cm = np.array([[float(x) for x in l.split()] for l in cm_lines[1:] if l.strip()])
    cm_lo, cm_hi, cm_diag, corr = cm[:, 0], cm[:, 2], cm[:, 3], cm[:, 4:]
    assert np.allclose(cm_lo[1:], cm_hi[:-1]) and corr.shape == (26, 26)
    asym = np.abs(corr - corr.T).max()
    assert asym < 1e-5 and np.allclose(np.diag(corr), 1)

    # Delta chi2 grid
    g = np.loadtxt(os.path.join(src, "DayaBay_DeltaChiSq_NO_3158days.txt"), comments="#")
    s2 = np.unique(g[:, 0]); dm = np.unique(g[:, 1])
    grid = np.full((len(s2), len(dm)), np.nan)
    grid[np.searchsorted(s2, g[:, 0]), np.searchsorted(dm, g[:, 1])] = g[:, 2]
    assert not np.isnan(grid).any()

    # ------------------------------------------------------------ write
    with h5py.File(out, "w") as f:
        set_attrs(f, oscar_version="0.1", oscar_primary=1, experiment="Daya Bay",
                  analysis="nGd IBD oscillation analysis, 3158 days",
                  title="Daya Bay reactor antineutrino oscillation data, 3158 days (nGd)",
                  release_version="0.1-example",
                  license="NOASSERTION",  # arXiv default licence on the data source, see /provenance
                  references=["arXiv:2211.14988", "arXiv:1607.05378"],
                  created=datetime.date.today().isoformat())

        # axes
        ax_E = axis_edges(f, "/axes/E_prompt", edges, "E_prompt", "MeV",
                          "Prompt energy after non-linearity correction (called 'true prompt energy' in the original files)")
        ax_H = axis_cat(f, "/axes/hall", halls, "detector", "Experimental hall")
        ax_P = axis_cat(f, "/axes/period", periods, "period",
                        "Data-taking period, named by number of operating antineutrino detectors (ADs)")
        ax_B = axis_cat(f, "/axes/background_source", bkg_labels, "x_background_source",
                        "Background category",
                        members=["accidental coincidences", "13C(alpha,n)16O", "AmC neutron source",
                                 "9Li/8He beta-n decays", "fast neutrons and muon-x"])
        ax_Enu = f.create_group("/axes/E_true_corr")
        set_attrs(ax_Enu, oscar_type="axis", kind="edges", variable="E_true", unit="MeV",
                  description="Antineutrino energy binning of the correlation matrix from arXiv:1607.05378")
        ax_Enu.create_dataset("edges", data=np.append(cm_lo, cm_hi[-1]))
        ax_Enu = "/axes/E_true_corr"
        ax_s2 = axis_points(f, "/axes/sin2_2theta13", s2, "sin2_2theta13", "1", "Grid points")
        ax_dm = axis_points(f, "/axes/dm2_32", dm, "dm2_32", "eV2", "Grid points")
        ax_D = axis_cat(f, "/axes/detector",
                        ["AD1", "AD2", "AD3", "AD8", "AD4", "AD5", "AD6", "AD7"], "detector",
                        "Antineutrino detector")
        ax_R = axis_cat(f, "/axes/reactor", ["D1", "D2", "L1", "L2", "L3", "L4"], "x_reactor_core",
                        "Reactor core (Daya Bay D1/D2, Ling Ao L1-L4)")

        src_main = "arXiv:2211.14988, supplementary material"
        hpe = [ax_H, ax_P, ax_E]

        array(f, "/observed", nobs, hpe, "events", "1",
              "Observed IBD candidates per hall and period, including backgrounds",
              normalization="per_bin", integer=0, origin="original", source=src_main)

        gp = array(f, "/predicted_signal", npred, hpe, "events", "1",
                   "Best-fit predicted IBD signal per hall and period, backgrounds subtracted",
                   normalization="per_bin", integer=0, origin="original", source=src_main)
        conditions(gp, {"sin2_2theta13": (0.0851, "1"), "dm2_32": (2.466e-3, "eV2")},
                   mass_ordering="normal", source="arXiv:2211.14988, abstract")

        array(f, "/background/total", bkg_total, hpe, "events", "1",
              "Total expected background per hall and period",
              normalization="per_bin", integer=0, origin="original", source=src_main)
        array(f, "/background/components", bkg_comp, [ax_H, ax_P, ax_B, ax_E], "events", "1",
              "Expected background per source",
              normalization="per_bin", integer=0, origin="original", source=src_main)

        # correlation matrix on its own binning
        m = f.create_group("/correlation")
        set_attrs(m, oscar_type="matrix", kind="correlation", unit="1", rows=[ax_Enu],
                  includes=["syst"],
                  description=("Correlation of systematic uncertainties of the expected far-site IBD spectrum, "
                               "binned in antineutrino energy"),
                  origin="original", source="arXiv:1607.05378, Fig. 29 (supplementary data)")
        m.create_dataset("values", data=corr)
        d = m.create_dataset("diag_uncertainty", data=cm_diag)
        set_attrs(d, representation="relative", kind="syst",
                  description="Relative systematic uncertainty per bin, as a fraction of the expected spectrum")

        ga = array(f, "/delta_chi2", grid, [ax_s2, ax_dm], "delta_chi2", "1",
                   "Official Delta chi2 surface", normalization="point",
                   origin="original", source=src_main)
        conditions(ga, {}, mass_ordering="normal")
        imin = np.unravel_index(np.argmin(grid), grid.shape)
        value(f, "/best_fit/sin2_2theta13", 0.0851, "1", "sin2_2theta13",
              "Best fit", error=0.0024, source="arXiv:2211.14988, abstract", origin="original")
        value(f, "/best_fit/dm2_32", 2.466e-3, "eV2", "dm2_32",
              "Best fit, normal ordering", error=0.060e-3,
              source="arXiv:2211.14988, abstract", origin="original")

        # detector constants (not part of the supplementary files)
        array(f, "/detectors/target_mass", np.array([19941, 19967, 19891, 19944, 19917, 19989, 19892, 19931.0]),
              [ax_D], "x_target_mass", "kg", "Target mass per AD",
              origin="original", source="arXiv:2211.14988")
        array(f, "/detectors/efficiency",
              np.array([0.7743, 0.7716, 0.8127, 0.8105, 0.9513, 0.9514, 0.9512, 0.9513]),
              [ax_D], "efficiency", "1", "Combined muon-veto and multiplicity-cut efficiency per AD",
              origin="original", source="arXiv:2211.14988")
        array(f, "/detectors/hall", np.array([0, 0, 1, 1, 2, 2, 2, 2], dtype=np.int64),
              [ax_D], "bin_index", "1", "Index into /axes/hall of the hall housing each AD", origin="original", source="arXiv:2211.14988",
              target_axis=ax_H)
        active = np.array([[1, 1, 1], [1, 1, 0], [1, 1, 1], [0, 1, 1],
                           [1, 1, 1], [1, 1, 1], [1, 1, 1], [0, 1, 1]], dtype=np.uint8)
        array(f, "/detectors/active", active, [ax_D, ax_P], "mask", "1",
              "1 if the AD was taking data in the period", dtype_hint="bool",
              origin="original", source="arXiv:2211.14988")
        L = np.array([
            [362.38, 371.76, 903.47, 817.16, 1353.62, 1265.32],
            [357.94, 368.41, 903.35, 816.90, 1354.23, 1265.89],
            [1332.48, 1358.15, 467.57, 489.58, 557.58, 499.21],
            [1337.43, 1362.88, 472.97, 495.35, 558.71, 501.07],
            [1919.63, 1894.34, 1533.18, 1533.63, 1551.38, 1524.94],
            [1917.52, 1891.98, 1534.92, 1535.03, 1554.77, 1528.05],
            [1925.26, 1899.86, 1538.93, 1539.47, 1556.34, 1530.08],
            [1923.15, 1897.51, 1540.67, 1540.87, 1559.72, 1533.18]])
        array(f, "/detectors/baseline", L, [ax_D, ax_R], "x_baseline", "m",
              "Distance between each AD and each reactor core",
              origin="original", source="arXiv:2211.14988")

        write_provenance(f, {
            "arxiv_2211_14988": dict(identifier="arXiv:2211.14988", match=["arXiv:2211.14988, supplementary"],
                title="Precision measurement of reactor antineutrino oscillation at kilometer-scale baselines by Daya Bay (ancillary files)",
                role="data", license="LicenseRef-arXiv-nonexclusive-1.0", terms_url="https://arxiv.org/licenses/nonexclusive-distrib/1.0/license.html",
                rights_holder="Daya Bay Collaboration",
                citation="F. P. An et al. (Daya Bay), Phys. Rev. Lett. 130, 161802 (2023), arXiv:2211.14988"),
            "arxiv_1607_05378": dict(identifier="arXiv:1607.05378", match=["arXiv:1607.05378"],
                title="Improved measurement of the reactor antineutrino flux and spectrum at Daya Bay",
                role="data", license="NOASSERTION", rights_holder="Daya Bay Collaboration",
                citation="F. P. An et al. (Daya Bay), Chin. Phys. C 41, 013002 (2017), arXiv:1607.05378"),
            "prl_130_161802": dict(identifier="doi:10.1103/PhysRevLett.130.161802", match=["arXiv:2211.14988"],
                title="Precision measurement of reactor antineutrino oscillation at kilometer-scale baselines by Daya Bay",
                role="reference", license="CC-BY-4.0", terms_url="https://creativecommons.org/licenses/by/4.0/", rights_holder="Daya Bay Collaboration",
                citation="F. P. An et al. (Daya Bay), Phys. Rev. Lett. 130, 161802 (2023)"),
        })

    print(f"wrote {out}; bkg component sum max dev = {max_sum_dev:.3f}; grid {grid.shape}, "
          f"grid min at s2={s2[imin[0]]}, dm={dm[imin[1]]}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
