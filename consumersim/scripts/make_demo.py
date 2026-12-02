"""Generate clearly synthetic demo profiles; not calibrated to any real consumer panel."""
from __future__ import annotations
import json, random, csv
from pathlib import Path

def main(root=None,n=84):
    root=Path(root) if root else Path(__file__).resolve().parents[1]/"data/demo"
    root.mkdir(parents=True,exist_ok=True)
    r=random.Random(20261111)
    brands=["Monster","Ghost","Celsius","Red Bull","C4","Alani","Rockstar","Reign"]
    options=["None, I would skip that day","I would buy another brand", "C4 or Ghost", "Any cheaper energy drink"]
    budgets=["very limited","limited","moderate","comfortable","very comfortable"]
    profiles=[];labels=[];clean=[]
    for i in range(1,n+1):
        brand=brands[r.randrange(len(brands))]
        price=round(r.uniform(1.8,4.2),2) if r.random()<.87 else None
        maximum=round((price or 3.0)+r.uniform(0.25,1.75),2) if r.random()<.89 else None
        budget=r.choices(budgets,weights=[10,27,36,22,5])[0]
        alt=options[r.randrange(len(options))]
        p={"agent_id":f"demo_{i:03d}","budget":budget,"drinks_per_week":r.choice([1,2,3,4,5,7,None]),
           "sugar_preference":r.choice(["sugar_free","regular","both_or_no_preference"]),
           "typical_price_usd_per_serving":price,"max_price_usd_per_serving":maximum,
           "activities":r.choice(["studying","before workouts","driving","commuting","morning routine"]),
           "motivation":r.choice(["caffeine","taste","routine","workout energy"]),"skip_reason":r.choice(["cost","nothing available","time"]),
           "brands":brand,"favorite_products":f"{brand} 16oz", "likes":"taste, convenience", "unavailable_alternative":alt,
           "purchase_location":r.choice(["grocery store","online","gas station"]),
           "discount_behavior":r.choice(["Discounts encourage bulk purchases.","Discounts do not change my habits."])}
        profiles.append(p)
        # Artificial labels here are for exercising the validation UI, NOT evidence of predictive validity.
        label=r.choice(["keep","switch","stop","buy_less",""])
        labels.append({"agent_id":p["agent_id"],"price_shock_label":label,"label_status":"synthetic",
                       "original_answer":"[synthetically generated demo answer]", "review_status":"unreviewed","reviewed_label":""})
        clean.append({"agent_id":p["agent_id"],"budget":budget,"drinks_per_week":p["drinks_per_week"],
                      "typical_price_usd_per_serving":price,"max_price_usd_per_serving":maximum,"review_flags":"synthetic_record"})
    def write(name,rows):
        with (root/name).open("w",newline="",encoding="utf-8") as f:
            wr=csv.DictWriter(f,fieldnames=rows[0].keys());wr.writeheader();wr.writerows(rows)
    write("cleaned_features.csv",clean)
    write("evaluation_labels_PRIVATE.csv",labels)
    write("manual_review_PRIVATE.csv",[{"agent_id":p["agent_id"],"issues":"synthetic_record"} for p in profiles])
    with (root/"agent_profiles.jsonl").open("w",encoding="utf-8") as f:
        for p in profiles:f.write(json.dumps(p)+"\n")
    (root/"qa_summary.json").write_text(json.dumps({"response_count":n,"agent_profiles_count":n,"notes":["SYNTHETIC demo data. No real respondent was simulated."]},indent=2),encoding="utf-8")
    print(f"Created {n} synthetic profiles in {root}")

if __name__=="__main__": main()
