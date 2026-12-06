"""Plugin 5 - InsightGenerator: turn the profile, the cleaning log and the statistics into findings."""
from __future__ import annotations

from typing import Annotated

from semantic_kernel.functions import kernel_function

from .common import fmt, plural, require_dict


def p_text(p: float) -> str:
    return "p < 0.001" if p < 0.001 else f"p = {p:.3f}"


class InsightPlugin:
    """Rule-based interpretation: what would a data scientist tell you after this EDA?"""

    @kernel_function(
        name="generate_insights",
        description="Interpret the results of the earlier steps (profile, cleaning, statistics) and write "
                    "plain-language insights and recommendations, ordered by importance.",
    )
    def generate_insights(
        self,
        profile: Annotated[dict, "output of DataProfiler.profile_dataset"],
        cleaning: Annotated[dict, "output of DataCleaner.clean_dataset"],
        statistics: Annotated[dict, "output of StatisticsAnalyzer.compute_statistics"],
    ) -> Annotated[dict, "headline, insights, recommendations and a text version"]:
        profile = require_dict(profile, "profile", keys=("rows", "columns", "quality_score", "columns_detail"))
        cleaning = require_dict(cleaning, "cleaning", keys=("log", "rows_after", "outliers"))
        statistics = require_dict(statistics, "statistics", keys=("numeric", "categorical", "correlations"))
        insights, recommendations = [], []

        def add(category, text, importance):
            insights.append({"category": category, "text": text, "importance": importance})

        # ---- data quality
        score = profile["quality_score"]
        level = "good" if score >= 90 else "fair" if score >= 70 else "poor"
        add("data quality", f"Data quality was {level}: {score}/100 before cleaning "
                            f"({profile['missing_percent']}% of cells missing, "
                            f"{plural(profile['duplicate_rows'], 'duplicate row')}).", 3 if score < 90 else 1)
        for problem in profile["problems"]:
            add("data quality", f"Problem found: {problem}.", 2)
        fixes = [entry for entry in cleaning["log"] if entry["step"] != "outliers"]
        if fixes:
            add("cleaning", f"{plural(len(fixes), 'cleaning action')} applied; the dataset now has "
                            f"{cleaning['rows_after']:,} rows, {cleaning['columns_after']} columns and "
                            f"{cleaning['missing_after']} missing values.", 2)
        for entry in cleaning["log"]:
            if entry["step"] == "valid ranges" and entry.get("count"):
                add("data quality", f"Impossible values: {entry['action']}.", 3)
        ids = [c for c, d in profile["columns_detail"].items() if d["type"] == "identifier"]
        if ids:
            add("data quality", f"{', '.join(ids)} identified as an ID column and left out of the statistics.", 1)

        # ---- distributions and outliers
        for col, s in statistics["numeric"].items():
            if s["shape"] != "roughly symmetric":
                add("distribution", f"'{col}' is {s['shape']} (skewness {fmt(s['skewness'])}): the mean "
                                    f"{fmt(s['mean'])} is pulled away from the median {fmt(s['median'])}.", 2)
                if s["skewness"] > 1 and s["min"] >= 0:
                    recommendations.append(f"Use the median for '{col}' or a log transform before modelling.")
        for col, o in cleaning["outliers"].items():
            if o["percent"] >= 1 or o["count"] <= 5:
                add("outliers", f"'{col}' has {plural(o['count'], 'outlier')} ({o['percent']}%) outside "
                                f"[{fmt(o['lower_fence'])}, {fmt(o['upper_fence'])}], e.g. "
                                f"{', '.join(fmt(v) for v in o['examples'][:3])}.", 2 if o["percent"] < 10 else 3)
        if any(o["percent"] >= 10 for o in cleaning["outliers"].values()):
            recommendations.append("Many IQR 'outliers' come from skewed distributions, not errors: "
                                   "check them before removing anything.")

        # ---- categories
        for col, c in statistics["categorical"].items():
            if c["top_share_percent"] and c["top_share_percent"] >= 70 and c["levels"] >= 2:
                add("categories", f"'{col}' is imbalanced: '{c['top']}' makes up {c['top_share_percent']}% "
                                  f"of rows.", 2)
                recommendations.append(f"Account for the imbalance in '{col}' (stratified sampling, class weights).")
            else:
                add("categories", f"'{col}' has {plural(c['levels'], 'level')}; the most common is '{c['top']}' "
                                  f"({c['top_share_percent']}%).", 1)

        # ---- relationships
        pairs = statistics["correlations"]["pairs"]
        for pair in [p for p in pairs if abs(p["r"]) >= 0.4][:5]:
            add("relationships", f"{pair['strength'].capitalize()} {pair['direction']} correlation between "
                                 f"'{pair['a']}' and '{pair['b']}' (r = {fmt(pair['r'])}).",
                3 if abs(pair["r"]) >= 0.6 else 2)
        if pairs and abs(pairs[0]["r"]) >= 0.6:
            recommendations.append(f"'{pairs[0]['a']}' and '{pairs[0]['b']}' are closely related "
                                   f"(r = {fmt(pairs[0]['r'])}): one could predict the other with regression, "
                                   "but avoid using both as features in the same linear model.")
        if pairs and abs(pairs[0]["r"]) < 0.4:
            add("relationships", "No strong linear relationship between the numeric columns "
                                 f"(strongest r = {fmt(pairs[0]['r'])}).", 1)

        # ---- group differences (ANOVA)
        for g in [g for g in statistics.get("group_differences", []) if g["significant"]][:4]:
            size = "large" if g["eta_squared"] >= 0.14 else "medium" if g["eta_squared"] >= 0.06 else "small"
            means = ", ".join(f"{k} {fmt(v)}" for k, v in list(g["group_means"].items())[:3])
            add("group differences", f"'{g['value']}' differs by '{g['group_by']}' ({size} effect, "
                                     f"eta² = {fmt(g['eta_squared'], 3)}, {p_text(g['p_value'])}); means: {means}.",
                3 if size == "large" else 2)
        if not [g for g in statistics.get("group_differences", []) if g["significant"]] and statistics["categorical"]:
            add("group differences", "No significant difference between groups for any numeric column.", 1)

        if not statistics["numeric"] and not statistics["categorical"]:
            add("content", "There are no numeric or categorical columns to analyse: the data looks like free text.", 3)
            recommendations.append("Use text analysis instead (cleaning, word counts, keywords, sentiment).")

        insights.sort(key=lambda i: -i["importance"])
        if not recommendations:
            recommendations.append("The data is clean and well behaved: it is ready for modelling.")
        top = [i["text"] for i in insights if i["importance"] == 3][:2]
        headline = (f"{profile['dataset']}: {profile['rows']:,} rows x {profile['columns']} columns, "
                    f"quality {score}/100. " + " ".join(top)).strip()
        text = "\n".join(f"- {i['text']}" for i in insights) + "\n\nRecommendations:\n" + \
               "\n".join(f"- {r}" for r in recommendations)
        return {
            "headline": headline,
            "insights": insights,
            "recommendations": recommendations,
            "text": text,
            "summary": f"{plural(len(insights), 'insight')} ({sum(i['importance'] == 3 for i in insights)} "
                       f"high importance), {plural(len(recommendations), 'recommendation')}",
        }
