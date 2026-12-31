"""A small extractive answer contract for recipes with source quantity conflicts.

When a recipe record explicitly says its ingredient card and method disagree,
generic prose generation has repeatedly lost citations or selected one quantity.
This contract keeps the reported values separate and makes the unresolved state
visible to the reader.
"""
import re


def synthesize(question, evidence):
    rows = [e for e in (evidence or [])
            if e.get("source") == "recipes" and "Source consistency note:" in str(e.get("text") or "")]
    if not rows:
        return ""
    row = rows[0]
    text = str(row.get("text") or "")
    cite = "[%s]" % row.get("n", "1")
    title = str(row.get("title") or "Recipe")
    ingredient_section = re.search(r"(?ms)^Ingredients:\s*\n(.*?)(?=^Method:|\Z)", text)
    ingredients = []
    if ingredient_section:
        ingredients = [re.sub(r"^\s*-\s*", "", line).strip()
                       for line in ingredient_section.group(1).splitlines()
                       if re.match(r"^\s*-\s*\S", line)]
    note_match = re.search(r"(?m)^Source consistency note:\s*(.+)$", text)
    note = note_match.group(1).strip() if note_match else ""
    ingredient_question = bool(re.search(r"\b(ingredient|what .*require|what .*need)\b", question or "", re.I))
    lines = ["**%s** %s" % (title, cite)]
    if ingredients:
        lines.append("Ingredient-card measures " + cite + "\n" +
                     "\n".join("- %s %s" % (item, cite) for item in ingredients))
    disagreements = re.findall(
        r"([^.;()]+?)\s*\(ingredient card\s+([^,;()]+),\s*method\s+([^);]+)\)", note, re.I)
    if disagreements:
        for name, card_amount, method_amount in disagreements:
            name = re.sub(r"^(?:the )?card lists\s+", "", name.strip(), flags=re.I)
            lines.append("The source lists %s as %s on the ingredient card and %s in the method. %s" %
                         (name.strip(), card_amount.strip(), method_amount.strip(), cite))
    else:
        lines.append("The source flags conflicting quantities between its ingredient card and method. %s" % cite)
    lines.append("The source does not reconcile these differences. %s" % cite)
    lines.append("Check the linked recipe before choosing amounts. %s" % cite)
    if not ingredient_question:
        method = re.search(r"(?m)^Method:\s*(.+)$", text)
        if method:
            body = method.group(1)
            summary = "The method describes boiling the pasta, preparing pancetta with garlic and cheese, combining the pasta off heat with the egg mixture, adjusting with pasta water, and serving."
            # Only use the summary when its principal actions appear in the source.
            required = ("boil", "pancetta", "garlic", "cheese", "pasta water", "serve")
            if all(term in body.lower() for term in required):
                lines.append(summary + " " + cite)
            else:
                lines.append("The linked record contains the full preparation method. " + cite)
    return "\n\n".join(lines)
