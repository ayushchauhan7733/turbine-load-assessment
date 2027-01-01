"""Check whether a wind turbine's loads at a site stay within its design loads.

Compares factored extreme loads, lifetime fatigue loads and turbulence at the
site with the values the turbine was designed for.
"""
import argparse
import csv
import math
from collections import defaultdict

# Reference turbulence intensity for each class in IEC 61400-1
IREF = {"A+": 0.18, "A": 0.16, "B": 0.14, "C": 0.12}


def read_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def check_extremes(loads, design):
    """Highest factored load for each component, with the load case that causes it."""
    worst = {}
    for r in loads:
        factored = abs(float(r["load"])) * float(r["safety_factor"])
        if r["component"] not in worst or factored > worst[r["component"]][0]:
            worst[r["component"]] = (factored, r["load_case"])
    return {c: {"load": worst[c][0], "case": worst[c][1], "use": worst[c][0] / d["extreme"]} for c, d in design.items()}


def weibull_shares(speeds, mean_speed, shape):
    """Share of the year in each wind speed bin."""
    scale = mean_speed / math.gamma(1 + 1 / shape)
    cdf = lambda v: 1 - math.exp(-((max(v, 0) / scale) ** shape))
    middle = [(a + b) / 2 for a, b in zip(speeds, speeds[1:])]
    edges = [speeds[0] - (middle[0] - speeds[0]), *middle, speeds[-1] + (speeds[-1] - middle[-1])]
    return [cdf(b) - cdf(a) for a, b in zip(edges, edges[1:])]


def check_fatigue(loads, design, mean_speed, shape, design_life=20):
    """Lifetime load: each wind speed's load, weighted by how often it blows."""
    by_component = defaultdict(list)
    for r in loads:
        by_component[r["component"]].append((float(r["wind_speed"]), float(r["equivalent_load"])))
    result = {}
    for c, d in design.items():
        points = sorted(by_component[c])
        if len(points) < 2:
            raise ValueError(f"{c}: needs fatigue loads at two or more wind speeds")
        m = d["slope"]
        shares = weibull_shares([v for v, _ in points], mean_speed, shape)
        damage = [p * load ** m for p, (_, load) in zip(shares, points)]
        lifetime = sum(damage) ** (1 / m)
        use = lifetime / d["fatigue"]
        result[c] = {"load": lifetime, "use": use, "life": design_life / use ** m,
                     "worst_speed": points[damage.index(max(damage))][0]}
    return result


def check_turbulence(rows, turbine_class):
    """Site turbulence against the normal turbulence model of IEC 61400-1."""
    out = []
    for r in rows:
        v, site = float(r["wind_speed"]), float(r["turbulence_intensity"])
        allowed = IREF[turbine_class] * (0.75 + 5.6 / v)
        out.append({"speed": v, "site": site, "allowed": allowed, "ok": site <= allowed})
    return out


def load_design(path):
    return {r["component"]: {"extreme": float(r["design_extreme"]), "fatigue": float(r["design_fatigue"]),
                             "slope": float(r["sn_slope"])} for r in read_csv(path)}


def save_results(extremes, fatigue, path):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["component", "extreme_load", "load_case", "extreme_use", "fatigue_load", "fatigue_use", "fatigue_life"])
        for c in extremes:
            e, d = extremes[c], fatigue[c]
            w.writerow([c, f"{e['load']:.0f}", e["case"], f"{e['use']:.4f}", f"{d['load']:.0f}", f"{d['use']:.4f}", f"{d['life']:.1f}"])


def save_chart(extremes, fatigue, turbulence, turbine_class, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    names = list(extremes)[::-1]
    fig, (left, right) = plt.subplots(1, 2, figsize=(12, 4.8), width_ratios=[1.4, 1])
    for shift, data, color, label in ((0.2, extremes, "#1f4e79", "Extreme"), (-0.2, fatigue, "#9db8d2", "Fatigue")):
        use = [100 * data[n]["use"] for n in names]
        y = [i + shift for i in range(len(names))]
        left.barh(y, use, 0.38, color=color, label=label)
        for a, u in zip(y, use):
            left.text(u + 1, a, f"{u:.0f}%", va="center", fontsize=9, color="#b3432b" if u > 100 else "#1d2733",
                      weight="bold" if u > 100 else "normal")
    left.axvline(100, color="#b3432b", lw=1.5)
    left.set_yticks(range(len(names)), names)
    left.set(title="Site load as a share of design load", xlabel="%", xlim=(0, 125))
    left.legend(frameon=False, ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.13))
    speed = [t["speed"] for t in turbulence]
    right.plot(speed, [100 * t["allowed"] for t in turbulence], color="#b3432b", lw=2, label=f"Class {turbine_class} limit")
    right.plot(speed, [100 * t["site"] for t in turbulence], "o-", color="#1f4e79", label="Site")
    right.set(title="Turbulence", xlabel="Wind speed (m/s)", ylabel="Turbulence intensity (%)", ylim=(0, None))
    right.legend(frameon=False)
    for ax in (left, right):
        ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("folder", help="folder with design_loads, extreme_loads, fatigue_loads and turbulence CSV files")
    p.add_argument("--mean-speed", type=float, required=True, help="long-term wind speed at hub height, m/s")
    p.add_argument("--shape", type=float, default=2.0, help="Weibull shape factor")
    p.add_argument("--turbine-class", choices=IREF, default="B", help="IEC turbulence class")
    p.add_argument("--life", type=float, default=20, help="design life in years")
    p.add_argument("--out", help="save results to this CSV file")
    p.add_argument("--chart", help="save a chart to this PNG file")
    a = p.parse_args()

    design = load_design(f"{a.folder}/design_loads.csv")
    extremes = check_extremes(read_csv(f"{a.folder}/extreme_loads.csv"), design)
    fatigue = check_fatigue(read_csv(f"{a.folder}/fatigue_loads.csv"), design, a.mean_speed, a.shape, a.life)
    turbulence = check_turbulence(read_csv(f"{a.folder}/turbulence.csv"), a.turbine_class)
    print(f"{'Component':22}{'Extreme':>8}  {'Caused by':30}{'Fatigue':>8}{'Life':>10}")
    for c in design:
        e, f = extremes[c], fatigue[c]
        life = f"{f['life']:.0f} y" if f["life"] < 100 else "over 100 y"
        print(f"{c:22}{e['use']:8.0%}  {e['case']:30}{f['use']:8.0%}{life:>11}")
    over = [f"{c} ({n})" for n, d in (("extreme", extremes), ("fatigue", fatigue)) for c in d if d[c]["use"] > 1]
    windy = [f"{t['speed']:g}" for t in turbulence if not t["ok"]]
    print(f"\nTurbulence above class {a.turbine_class} at: {', '.join(windy) + ' m/s' if windy else 'no wind speed'}")
    print("RESULT: " + ("over the design load: " + "; ".join(over) if over else "all loads are within the design"))
    if a.out:
        save_results(extremes, fatigue, a.out)
    if a.chart:
        save_chart(extremes, fatigue, turbulence, a.turbine_class, a.chart)


if __name__ == "__main__":
    main()
