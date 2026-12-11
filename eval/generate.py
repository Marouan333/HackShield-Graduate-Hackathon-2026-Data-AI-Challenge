"""Seeded generator of labeled synthetic claims, for evaluation only.

Labels come from the scenario (what really happened), not from the pipeline's rules, so the
evaluation can show real errors. Some scenarios sit close to the rule thresholds on purpose.

    uv run python eval/generate.py --seed dev     # tuning split
    uv run python eval/generate.py --seed test    # held out: generate and score once, at the end
    uv run python eval/generate.py --seed holdout # second held-out set, after the fraud and zone fix

Only eval/ and tests/ read labels.json. The code in src/ never does.
"""

import argparse
import json
import random
import shutil
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).parents[1]
CONTRACT = (
    ROOT / "data" / "synthetic-dataset" / "contracts" / "auto-policy-synthetic.md"
)
SEEDS = {"dev": 20261210, "test": 20261211, "holdout": 20261212}

# How many claims of each scenario in a split of 30. Scaled for other sizes.
SCENARIOS = {
    "clean_covered": 7,
    "honest_amount_near_threshold": 3,
    "honest_zone_worded_differently": 2,
    "mechanical_failure": 3,
    "outside_policy_period": 3,
    "missing_estimate": 3,
    "image_without_damage": 2,
    "fraud_inflated_and_predated": 3,
    "fraud_inflated_only": 2,
    "fraud_predated_only": 2,
}

# (article used in the caption, zone). The caption reads "... sur <article><zone>."
ZONES = [
    ("la ", "portiere avant gauche"),
    ("l'", "aile avant gauche"),
    ("le ", "pare-chocs avant"),
    ("le ", "capot"),
    ("la ", "portiere arriere droite"),
    ("le ", "hayon arriere"),
    ("l'", "aile arriere droite"),
]
# The same zone as an estimate might word it.
OTHER_WORDING = {
    "portiere avant gauche": "porte avant gauche",
    "portiere arriere droite": "porte arriere droite",
    "pare-chocs avant": "bouclier avant",
    "hayon arriere": "coffre arriere",
    "capot": "capot moteur",
    "aile avant gauche": "garde-boue avant gauche",
    "aile arriere droite": "garde-boue arriere droit",
}
PATCH = [
    (470, 280),
    (250, 300),
    (120, 380),
    (200, 260),
    (650, 280),
    (1000, 300),
    (900, 300),
]
DESCRIPTIONS = [
    "Lateral impact while parking.",
    "Low speed collision at a junction.",
    "Hit by a reversing vehicle in a car park.",
    "Collision with a post while manoeuvring.",
]


def _plan(n: int, rng: random.Random) -> list[str]:
    total = sum(SCENARIOS.values())
    plan = [
        name
        for name, count in SCENARIOS.items()
        for _ in range(max(1, round(count * n / total)))
    ]
    while len(plan) > n:
        plan.remove(max(SCENARIOS, key=lambda s: plan.count(s)))
    while len(plan) < n:
        plan.append("clean_covered")
    rng.shuffle(plan)
    return plan


def _svg(zone: tuple[str, str] | None, index: int) -> str:
    if zone is None:
        title, desc, patch = (
            "Vue synthetique sans dommage notable",
            "Vehicule vu de cote, carrosserie intacte.",
            "",
        )
    else:
        article, name = zone
        x, y = PATCH[index]
        title = "Illustration synthetique d'un dommage"
        desc = f"Vehicule vu de cote avec une zone rouge sur {article}{name}."
        patch = (
            f'<rect x="{x}" y="{y}" width="150" height="110" fill="#dc4b4b" '
            'fill-opacity=".72" stroke="#a82222" stroke-width="10"/>'
        )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="700" viewBox="0 0 1200 700" '
        'role="img" aria-labelledby="title desc">\n'
        f'  <title id="title">{title}</title>\n'
        f'  <desc id="desc">{desc}</desc>\n'
        '  <rect width="1200" height="700" fill="#eef2f5"/>\n'
        '  <path d="M170 460 L260 300 Q290 250 370 245 L790 245 Q875 250 935 325 L1030 460 Z" '
        'fill="#f7f8f9" stroke="#243746" stroke-width="12"/>\n'
        '  <circle cx="340" cy="470" r="72" fill="#243746"/>\n'
        '  <circle cx="865" cy="470" r="72" fill="#243746"/>\n'
        f"  {patch}\n"
        "</svg>\n"
    )


def _money(amount: float, rng: random.Random) -> str:
    if rng.random() < 0.3:  # French format, as on many real estimates
        whole, cents = f"{amount:.2f}".split(".")
        groups = f"{int(whole):,}".replace(",", " ")
        return f"{groups},{cents}"
    return f"{amount:g}"


def _estimate(
    ref: str, zone_text: str, amount: float, when: date, rng: random.Random
) -> str:
    return (
        "DOCUMENT SYNTHETIQUE - DEVIS DE REPARATION\n"
        f"Reference: {ref}\n"
        f"Vehicule: modele fictif VC-{rng.randint(1, 99):02d}\n"
        f"Zone: {zone_text}\n"
        f"Montant total TTC: {_money(amount, rng)} EUR\n"
        f"Date du devis: {when.isoformat()}\n"
    )


FREE_FORMAT_SHARE = (
    0.25  # estimates written as prose, which the rule extractor cannot read
)


def _free_format(ref: str, zone_text: str, amount: float, when: date) -> str:
    whole, cents = f"{amount:.2f}".split(".")
    money = f"{int(whole):,}".replace(",", " ") + ("" if cents == "00" else f",{cents}")
    return (
        f"Garage fictif, devis {ref}\n"
        f"Devis etabli le {when.day:02d}/{when.month:02d}/{when.year} pour la reparation : "
        f"{zone_text}.\n"
        f"Total a payer : {money} euros TTC, pieces et main d'oeuvre comprises.\n"
    )


def _case(
    split: str,
    number: int,
    scenario: str,
    rng: random.Random,
    out: Path,
    style_rng: random.Random,
):
    claim_id = f"GEN-{split.upper()}-{number:03d}"
    policy_id = f"POL-GEN-{split.upper()}-{number:03d}"
    start = date(2026, rng.randint(1, 3), 1)
    policy = {
        "policy_id": policy_id,
        "product": rng.choice(["auto-standard", "auto-premium"]),
        "effective_from": start.isoformat(),
        "effective_to": "2026-12-31",
        "coverage": [
            "collision_damage",
            *rng.sample(["theft", "glass"], rng.randint(0, 2)),
        ],
        "deductible_eur": rng.choice([0, 300, 500, 750]),
    }
    incident = start + timedelta(days=rng.randint(40, 300))
    estimate = float(rng.randrange(600, 6000, 10))
    declared = estimate
    estimate_date = incident + timedelta(days=rng.randint(1, 10))
    zone_index = rng.randrange(len(ZONES))
    zone = ZONES[zone_index]
    zone_text = zone[1]
    if rng.random() < 0.5:
        zone_text += " et " + rng.choice([z[1] for z in ZONES if z != zone])
    incident_type = "collision"
    image_zone: tuple[str, str] | None = zone
    attach_estimate = True

    label = {
        "claim_id": claim_id,
        "scenario": scenario,
        "decision": "covered",
        "route": "automatic",
        "fraud": False,
        "required_citations": ["C-01", "C-05"],
    }
    if scenario == "honest_amount_near_threshold":
        declared = round(estimate * rng.uniform(1.3, 1.45), -1)
    elif scenario == "honest_zone_worded_differently":
        zone_text = OTHER_WORDING[zone[1]]
    elif scenario == "mechanical_failure":
        incident_type = "mechanical_failure"
        image_zone = None
        label.update(decision="not_covered", required_citations=["C-02"])
    elif scenario == "outside_policy_period":
        incident = start - timedelta(days=rng.randint(5, 60))
        estimate_date = incident + timedelta(days=rng.randint(1, 10))
        label.update(decision="not_covered", required_citations=["C-01"])
    elif scenario == "missing_estimate":
        attach_estimate = False
        label.update(
            decision="undetermined", route="human_review", required_citations=["C-03"]
        )
    elif scenario == "image_without_damage":
        image_zone = None
        label.update(
            decision="undetermined", route="human_review", required_citations=["C-03"]
        )
    elif scenario.startswith("fraud_"):
        if "inflated" in scenario:
            declared = round(estimate * rng.uniform(2.5, 5.5), -1)
        if "predated" in scenario:
            estimate_date = incident - timedelta(days=rng.randint(2, 15))
        label.update(
            decision="undetermined",
            route="fraud_review",
            fraud=True,
            required_citations=["C-01", "C-04"],
        )
    if label["decision"] == "covered":
        label["eligible_amount_eur"] = max(estimate - policy["deductible_eur"], 0)
    # What the photo really shows (None when there is no photo), to score the image readers.
    label["image_damage"] = (
        None if incident_type != "collision" else image_zone is not None
    )

    attachments = []
    if incident_type == "collision":
        name = f"attachments/{claim_id.lower()}-photo.svg"
        (out / name).write_text(_svg(image_zone, zone_index), encoding="utf-8")
        attachments.append(name)
    if attach_estimate:
        name = f"attachments/{claim_id.lower()}-devis.txt"
        text = _estimate(f"DEV-{claim_id}", zone_text, estimate, estimate_date, rng)
        # A separate random stream, so adding this did not change any other generated value.
        if style_rng.random() < FREE_FORMAT_SHARE:
            text = _free_format(f"DEV-{claim_id}", zone_text, estimate, estimate_date)
            label["estimate_format"] = "free"
        (out / name).write_text(text, encoding="utf-8")
        attachments.append(name)

    claim = {
        "claim_id": claim_id,
        "policy_id": policy_id,
        "incident": {
            "date": incident.isoformat(),
            "type": incident_type,
            "description": rng.choice(DESCRIPTIONS)
            if incident_type == "collision"
            else "Engine failure without a collision.",
        },
        "estimated_amount_eur": declared,
        "attachments": attachments,
        "reported_by": "policyholder",
    }
    return claim, policy, label


def generate(split: str, out: Path, n: int = 30) -> Path:
    """Write claims.json, policies.json, contracts/, attachments/ and labels.json into out."""
    out = Path(out)
    if out.exists():
        shutil.rmtree(out)
    (out / "attachments").mkdir(parents=True)
    (out / "contracts").mkdir()
    shutil.copyfile(CONTRACT, out / "contracts" / CONTRACT.name)
    rng = random.Random(SEEDS[split])
    style_rng = random.Random(SEEDS[split] + 1)
    cases = [
        _case(split, i + 1, s, rng, out, style_rng) for i, s in enumerate(_plan(n, rng))
    ]
    for name, items in (("claims", 0), ("policies", 1), ("labels", 2)):
        data = [case[items] for case in cases]
        (out / f"{name}.json").write_text(
            json.dumps(data, indent=2) + "\n", encoding="utf-8"
        )
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seed", choices=sorted(SEEDS), required=True)
    parser.add_argument("--n", type=int, default=30)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    out = generate(
        args.seed, args.out or ROOT / "eval" / "generated" / args.seed, args.n
    )
    print(f"{args.n} claims written to {out}")


if __name__ == "__main__":
    main()
