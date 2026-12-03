"""Convert the KM3NeT ORCA6 433 kton-yr open-data release to OSCAR 0.1.

Usage: python -I convert_orca6.py <source_dir> <output_h5>

<source_dir> must contain ORCA6_433kton_v_0_5.h5 (uproot conversion of the
original ROOT file) and chi2_landscape_{NO,IO}.csv.
"""
import sys
import os
import datetime
import numpy as np
import h5py

STR = h5py.string_dtype("utf-8")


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

def axis(f, path, kind, variable, description, data=None, unit=None, labels=None, codes=None,
         members=None, **kw):
    g = f.create_group(path)
    set_attrs(g, oscar_type="axis", kind=kind, variable=variable, description=description, **kw)
    if unit is not None:
        set_attrs(g, unit=unit)
    if kind == "edges":
        g.create_dataset("edges", data=np.asarray(data, float))
    elif kind == "points":
        g.create_dataset("points", data=np.asarray(data, float))
    else:
        g.create_dataset("labels", data=np.array(labels, dtype=object), dtype=STR)
        if codes is not None:
            g.create_dataset("codes", data=np.asarray(codes, np.int64))
        if members is not None:
            g.create_dataset("members", data=np.array(members, dtype=object), dtype=STR)
    return path


def array(f, path, values, axes, quantity, unit, description, sparse_indices=None, **kw):
    g = f.create_group(path)
    set_attrs(g, oscar_type="array", axes=list(axes), quantity=quantity, unit=unit,
              description=description, **kw)
    if sparse_indices is not None:
        set_attrs(g, storage="sparse_coo", fill_value=0.0)
        g.create_dataset("indices", data=sparse_indices.astype(np.int32), compression="gzip", shuffle=True)
    g.create_dataset("values", data=values, compression="gzip", shuffle=True)
    return g


def sumw2(g, data, unit):
    u = g.create_group("uncertainties")
    d = u.create_dataset("mc_stat", data=data, compression="gzip", shuffle=True)
    set_attrs(d, kind="mc_stat", representation="sumw2", unit=unit,
              description="Sum of squared MC weights, column WE of the original release",
              inferred=["representation"])


def value(f, path, val, unit, variable, description, **kw):
    g = f.create_group(path)
    set_attrs(g, oscar_type="value", value=val, unit=unit, variable=variable,
              description=description, **kw)


def read_chi2(fname, has_best_row):
    a = np.loadtxt(fname, delimiter=",", skiprows=1)
    best = a[0] if has_best_row else None
    g = a[1:] if has_best_row else a
    th, dm = np.unique(g[:, 0]), np.unique(g[:, 1])
    grid = np.full((len(th), len(dm)), np.nan)
    grid[np.searchsorted(th, g[:, 0]), np.searchsorted(dm, g[:, 1])] = g[:, 2]
    return th, dm, grid, best


def main(src, out):
    fin = h5py.File(os.path.join(src, "ORCA6_433kton_v_0_5.h5"), "r")
    E_true = fin["E_true_axis/edges"][()]
    C_true = fin["Ct_true_axis/edges"][()]
    E_reco = fin["E_reco_axis/edges"][()]
    C_reco = fin["Ct_reco_axis/edges"][()]
    nE, nC = len(E_reco) - 1, len(C_reco) - 1
    r = {k: fin["binned_nu_response"][k][()] for k in fin["binned_nu_response"]}
    d = {k: fin["binned_data"][k][()] for k in fin["binned_data"]}
    m = {k: fin["binned_muon"][k][()] for k in fin["binned_muon"]}

    # 1-based ROOT bin numbers -> 0-based indices
    def reco_index(t):
        return t["E_reco_bin"] - 1, t["Ct_reco_bin"] - 1, t["AnaClass"] - 1

    observed = np.full((nE, nC, 3), np.nan)
    observed[reco_index(d)] = d["W"]
    muons = np.full((nE, nC, 3), np.nan)
    muons_w2 = np.full((nE, nC, 3), np.nan)
    muons[reco_index(m)] = m["W"]
    muons_w2[reco_index(m)] = m["WE"]
    assert not np.isnan(observed).any() and not np.isnan(muons).any()
    assert observed.sum() == 5828  # arXiv:2408.07015: 5828 neutrino candidates

    pdg_codes = np.array([-16, -14, -12, 12, 14, 16])
    channels = ["CC:nutaubar", "CC:numubar", "CC:nuebar", "CC:nue", "CC:numu", "CC:nutau",
                "NC:nue+numu+nutau", "NC:nuebar+numubar+nutaubar"]
    cc = r["IsCC"].astype(bool)
    assert set(np.unique(r["Pdg"][~cc])) == {-14, 14}, "NC rows expected only for Pdg +-14"
    base = np.stack([r["E_true_bin"] - 1, r["Ct_true_bin"] - 1,
                     r["E_reco_bin"] - 1, r["Ct_reco_bin"] - 1, r["AnaClass"] - 1], axis=1)
    chan = np.where(cc, np.searchsorted(pdg_codes, r["Pdg"]), 6 + (r["Pdg"] < 0))

    # high-energy normalisation region used in the analysis (per Newtrinos.jl implementation)
    E_true_geo = np.sqrt(E_true[:-1] * E_true[1:])
    assert np.allclose(np.unique(r["E_true_bin_center"]), E_true_geo[np.unique(r["E_true_bin"] - 1)])
    he_region = np.stack([E_true_geo > 100, E_true_geo > 500], axis=1).astype(np.uint8)  # [E_true, (NC, CC)]

    # analysis mask: up-going only; HPT and LPT drop the highest E_reco bin
    mask = np.zeros((nE, nC, 3), np.uint8)
    up = C_reco[1:] <= 0
    mask[:, up, :] = 1
    mask[-1, :, 0] = 0
    mask[-1, :, 2] = 0

    th_no, dm_no, chi_no, best_no = read_chi2(os.path.join(src, "chi2_landscape_NO.csv"), True)
    th_io, dm_io, chi_io, _ = read_chi2(os.path.join(src, "chi2_landscape_IO.csv"), False)
    assert np.allclose(th_no, th_io)
    n_missing_io = int(np.isnan(chi_io).sum())

    src_rel = "KM3NeT open data, ORCA6_433kton_v_0_5.root"
    W_UNIT = "m2 s sr GeV"
    W_INCLUDES = ["exposure", "target_count", "cross_section", "efficiency", "bin_width_true", "solid_angle"]
    idx = np.column_stack([base, chan])

    with h5py.File(out, "w") as f:
        set_attrs(f, oscar_version="0.1", oscar_primary=1, experiment="KM3NeT/ORCA",
                  analysis="ORCA6 atmospheric neutrino oscillations, 433 kton-years",
                  title="KM3NeT/ORCA6 433 kton-yr oscillation data and detector response",
                  release_version="0.1-example", license="CC-BY-4.0",
                  references=["arXiv:2408.07015"],
                  created=datetime.date.today().isoformat())

        aEt = axis(f, "/axes/E_true", "edges", "E_true", "True neutrino energy", E_true, "GeV", scale="log")
        aCt = axis(f, "/axes/cos_zenith_true", "edges", "cos_zenith_true",
                   "True cosine zenith; -1 = up-going", C_true, "1")
        aEr = axis(f, "/axes/E_reco", "edges", "E_reco", "Reconstructed energy", E_reco, "GeV")
        aCr = axis(f, "/axes/cos_zenith_reco", "edges", "cos_zenith_reco",
                   "Reconstructed cosine zenith; -1 = up-going", C_reco, "1")
        aCl = axis(f, "/axes/class", "categories", "sample",
                   "Analysis event class (AnaClass 1, 2, 3 in the original release)",
                   labels=["HPT", "showers", "LPT"], codes=[1, 2, 3],
                   members=["high-purity tracks", "showers", "low-purity tracks"])
        aCh = axis(f, "/axes/channel", "categories", "channel", "True neutrino interaction channel",
                   labels=channels)
        set_attrs(f[aCh], inferred=["labels"])
        aInt = axis(f, "/axes/interaction", "categories", "interaction", "Interaction type",
                    labels=["NC", "CC"])
        aTh = axis(f, "/axes/theta23", "points", "theta23", "Grid points", th_no, "deg")
        aDmNO = axis(f, "/axes/dm2_31_NO", "points", "dm2_31", "Grid points, normal ordering", dm_no, "eV2")
        aDmIO = axis(f, "/axes/dm2_31_IO", "points", "dm2_31", "Grid points, inverted ordering (negative)", dm_io, "eV2")
        reco = [aEr, aCr, aCl]

        mk = array(f, "/masks/analysis", mask, reco, "mask", "1",
                   "Bins used in the official fit: up-going reco directions; highest E_reco bin excluded for HPT and LPT",
                   dtype_hint="bool", origin="derived",
                   source="arXiv:2408.07015, Newtrinos.jl implementation")

        g = array(f, "/observed", observed, reco, "events", "1",
                  "Observed events for the full 433 kton-yr exposure, all reco bins",
                  normalization="per_bin", integer=1, mask="/masks/analysis",
                  origin="original", source=src_rel)

        g = array(f, "/background/atm_muons", muons, reco, "events", "1",
                  "Expected atmospheric-muon background for the full exposure",
                  normalization="per_bin", mask="/masks/analysis", integer=0,
                  origin="original", source=src_rel)
        sumw2(g, muons_w2, "1")

        resp = f.create_group("/response")
        set_attrs(resp, oscar_type="response", representation="binned_matrix",
                  description="Binned response from true (E, cos zenith) to reco (E, cos zenith, class) per channel",
                  true_variables=["E_true", "cos_zenith_true"], reco_space=reco, channels=aCh,
                  components=["/response/matrix"], includes=W_INCLUDES,
                  input_quantity="flux", input_unit="m-2 s-1 sr-1 GeV-1",
                  inferred=["includes", "input_unit"], origin="original", source=src_rel)
        g = array(f, "/response/matrix", r["W"], [aEt, aCt, aEr, aCr, aCl, aCh],
                  "response", W_UNIT, "Response matrix entries (sparse)",
                  sparse_indices=idx, normalization="per_bin", origin="original", source=src_rel,
                  inferred=["unit"])
        sumw2(g, r["WE"], "m4 s2 sr2 GeV2")

        array(f, "/masks/he_norm_region", he_region, [aEt, aInt], "mask", "1",
              "True-energy region of the high-energy normalisation systematic: NC above 100 GeV, CC above 500 GeV (bin geometric centre)",
              dtype_hint="bool", origin="derived",
              source="arXiv:2408.07015, Newtrinos.jl implementation")

        g = array(f, "/chi2/NO", chi_no, [aTh, aDmNO], "chi2", "1",
                  "Official chi2 landscape, normal ordering", normalization="point",
                  origin="original", source="KM3NeT open data, chi2_landscape_NO.csv")
        c = g.create_group("conditions"); set_attrs(c, mass_ordering="normal")
        g = array(f, "/chi2/IO", chi_io, [aTh, aDmIO], "chi2", "1",
                  "Official chi2 landscape, inverted ordering", normalization="point",
                  origin="original", source="KM3NeT open data, chi2_landscape_IO.csv")
        c = g.create_group("conditions"); set_attrs(c, mass_ordering="inverted")

        value(f, "/best_fit/NO/theta23", best_no[0], "deg", "theta23", "Best fit, normal ordering",
              origin="original", source="KM3NeT open data, chi2_landscape_NO.csv, first data row")
        value(f, "/best_fit/NO/dm2_31", best_no[1], "eV2", "dm2_31", "Best fit, normal ordering",
              origin="original", source="KM3NeT open data, chi2_landscape_NO.csv, first data row")
        value(f, "/best_fit/NO/chi2", best_no[2], "1", "chi2", "Minimum chi2, normal ordering",
              origin="original", source="KM3NeT open data, chi2_landscape_NO.csv, first data row")
        value(f, "/exposure/exposure", 433.0e3, "ton_year", "x_exposure",
              "Exposure of the high-purity neutrino sample (433 kton-years)",
              origin="original", source="arXiv:2408.07015, abstract")

        write_provenance(f, {
            "km3net_orca6": dict(identifier="https://opendata.km3net.de/dataset.xhtml?persistentId=doi:10.5072/FK2/Y0UXVW",
                match=["KM3NeT open data"], title="Oscillation Analysis ORCA433kt-y / ORCA 6", version="file v0.5",
                role="data", license="CC-BY-4.0", terms_url="https://creativecommons.org/licenses/by/4.0/", rights_holder="KM3NeT Collaboration",
                citation="KM3NeT Collaboration, JHEP 10 (2024) 206, arXiv:2408.07015"),
            "jhep_2024_206": dict(identifier="doi:10.1007/JHEP10(2024)206", match=["arXiv:2408.07015"],
                title="Measurement of neutrino oscillation parameters with the first six detection units of KM3NeT/ORCA",
                role="reference", license="CC-BY-4.0", terms_url="https://creativecommons.org/licenses/by/4.0/", rights_holder="KM3NeT Collaboration",
                citation="KM3NeT Collaboration, JHEP 10 (2024) 206, arXiv:2408.07015"),
        })

    print(f"wrote {out}: obs={observed.sum():.0f}, in-mask obs={observed[mask.astype(bool)].sum():.0f}, "
          f"CC nnz={cc.sum()}, NC nnz={(~cc).sum()}, IO missing={n_missing_io}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
