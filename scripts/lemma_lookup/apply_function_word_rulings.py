"""Function words follow Logeion's parse; Doric/Aeolic cross-references followed (Dec 8).

    python scripts/lemma_lookup/apply_function_word_rulings.py

Ruling (El Enano, Dec 8): function words filed under another word in the dictionaries follow
Logeion's stored parse (greCy-tools lemma_rules.yaml xref.function_logeion), with ἕ pinned (ind.he);
καθάπερ stays open (no stored parse) and is not touched. The same commit in greCy-tools fixes the
cross-reference classifier: Doric/Aeolic ᾱ -> Attic η pointers are followed (kind a), and a bare -ως
ending no longer makes a function word.

MAP is the validator's lemma-level remaps that changed with those rules (greCy-tools
validate_lemmas.py, offline, against this table and gold). Applied to the lookup table, the
exception table and the converted UD-PROIEL gold. In addition the forms of μᾶλλον and μάλιστα,
filed under μάλα, get their own lemma (Logeion parses them as themselves).
Gold: the original lemma goes to ProielLemma= when none is recorded; a ProielLemma= equal to the
new lemma is dropped. Idempotent.
"""
import json
import sys
import unicodedata as ud
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from format_tables import dumps  # noqa: E402

TABLE = ROOT / "data" / "lookup_normalization" / "grc_lemma_lookup.json"
EXC = ROOT / "data" / "lookup_normalization" / "grc_lemma_exc.json"
GOLD = ROOT / "assets" / "UD_Ancient_Greek-PROIEL"
MAP = {
    "Δάμαρχος": "Δήμαρχος",  # xref.follow
    "Δάμων": "Δήμων",  # xref.follow
    "Δαμάγητος": "Δημάγητος",  # xref.follow
    "Δαμάρετος": "Δημάρετος",  # xref.follow
    "Δαμαγόρας": "Δημαγόρας",  # xref.follow
    "Δαματρία": "Δημητρία",  # xref.follow
    "Δαμοκλείδας": "Δημοκλείδης",  # xref.follow
    "Δαμοκλῆς": "Δημοκλῆς",  # xref.follow
    "Δαμοκράτεια": "Δημοκράτεια",  # xref.follow
    "Δαμοκράτης": "Δημοκράτης",  # xref.follow
    "Δαμομένης": "Δημομένης",  # xref.follow
    "Δαμοτέλης": "Δημοτέλης",  # xref.follow
    "Δαμόκριτος": "Δημόκριτος",  # xref.follow
    "Δαμόξενος": "Δημόξενος",  # xref.follow
    "Δαμόστρατος": "Δημόστρατος",  # xref.follow
    "Δαμότιμος": "Δημότιμος",  # xref.follow
    "Δαμόφαντος": "Δημόφαντος",  # xref.follow
    "Δαμόφιλος": "Δημόφιλος",  # xref.follow
    "Δαμώ": "Δημώ",  # xref.follow
    "Δᾶλος": "Δῆλος",  # xref.follow
    "Εὔδαμος": "Εὔδημος",  # xref.follow
    "Ζευξίδαμος": "Ζευξίδημος",  # xref.follow
    "Καφισίς": "Κηφισίς",  # xref.follow
    "Κλείδαμος": "Κλείδημος",  # xref.follow
    "Κομάτας": "Κομήτης",  # xref.follow
    "Κυλλάνιος": "Κυλλήνιος",  # xref.follow
    "Κύμα": "Κύμη",  # xref.follow
    "Λαμνιάς": "Λημνιάς",  # xref.follow
    "Λαμνόθεν": "Λημνόθεν",  # xref.follow
    "Λατοΐδας": "Λητοΐδης",  # xref.follow
    "Λατῷος": "Λητῷος",  # xref.follow
    "Μεσσάνα": "Μεσσήνη",  # xref.follow
    "Μναμοσύνα": "Μνημοσύνη",  # xref.follow
    "Πάγασος": "Πήγασος",  # xref.follow
    "Παγασίς": "Πηγασίς",  # xref.follow
    "Πελλάνα": "Πελλήνη",  # xref.follow
    "Πολυμνάστιος": "Πολυμνήστιος",  # xref.follow
    "Πολύφαμος": "Πολύφημος",  # xref.follow
    "βῶς": "βοῦς",  # prec.logeion_parse
    "γαπετής": "γηπετής",  # xref.follow
    "γατομέω": "γητομέω",  # xref.follow
    "γνῷς": "γιγνώσκω",  # prec.logeion_parse
    "δίκα": "δίκη",  # xref.follow
    "δαμότις": "δημότις",  # xref.follow
    "δημοσίᾳ": "δημόσιος",  # prec.logeion_parse
    "διχαλός": "δίχηλος",  # xref.follow
    "διόπερ": "διό",  # prec.logeion_parse
    "εἰδώς": "οἶδα",  # prec.logeion_parse
    "εὐαγορία": "εὐηγορία",  # xref.follow
    "εὐθύ": "εὐθύς",  # prec.logeion_parse
    "ζαλέω": "ζηλέω",  # xref.follow
    "θοίνα": "θοίνη",  # xref.follow
    "καλήτης": "κηλήτης",  # xref.follow
    "καλῶς": "καλός",  # prec.logeion_parse
    "κναμίς": "κνημίς",  # xref.follow
    "κρυφηδόν": "κρυφῇ",  # prec.logeion_parse
    "λόχονδε": "λόχος",  # prec.logeion_parse
    "λᾶμα": "λῆμα",  # xref.follow
    "μάνυσις": "μήνυσις",  # xref.follow
    "μάτα": "μάτη",  # xref.follow
    "μήτι": "μήτις",  # prec.lsj
    "μαλοφορέω": "μηλοφορέω",  # xref.follow
    "μελίγαρυς": "μελίγηρυς",  # xref.follow
    "μεσσόγεως": "μεσόγαιος",  # prec.logeion_parse
    "νεοθαλής": "νεοθηλής",  # xref.follow
    "οὐθαμῶς": "οὐδαμῶς",  # xref.follow
    "πάθα": "πάθη",  # xref.follow
    "παλός": "πηλός",  # xref.follow
    "παρόω": "πηρόω",  # xref.follow
    "πλατίον": "πλησίος",  # xref.follow
    "ποδάνεμος": "ποδήνεμος",  # xref.follow
    "προάγορος": "προήγορος",  # xref.follow
    "σασαμόπαστος": "σησαμόπαστος",  # xref.follow
    "σασαμόφωκτος": "σησαμόφωκτος",  # xref.follow
    "σαφανής": "σαφηνής",  # xref.follow
    "σελαναία": "σεληναία",  # xref.follow
    "σιδαρόδετος": "σιδηρόδετος",  # xref.follow
    "στάμων": "στήμων",  # xref.follow
    "στᾶθος": "στῆθος",  # xref.follow
    "συανία": "συηνία",  # xref.follow
    "συγκυναγός": "συγκυνηγός",  # xref.follow
    "σύλλαψις": "σύλληψις",  # xref.follow
    "σῦλα": "σύλη",  # xref.follow
    "ταΰσιος": "τηΰσιος",  # xref.follow
    "ταχέως": "ταχύς",  # prec.logeion_parse
    "ταύτῃ": "οὗτος",  # prec.logeion_parse
    "τιματάς": "τιμητής",  # xref.follow
    "τύχα": "τύχη",  # xref.follow
    "φαγός": "φηγός",  # xref.follow
    "χρυσοκόμας": "χρυσοκόμης",  # xref.follow
    "ἀγασώς": "ἀγαθός",  # prec.logeion_parse
    "ἀλαθής": "ἀληθής",  # xref.follow
    "ἀμνάμων": "ἀμνήμων",  # xref.follow
    "ἀναγέομαι": "ἀνηγέομαι",  # xref.follow
    "ἀνεμόεις": "ἠνεμόεις",  # xref.follow
    "ἀποτραγοπώγων": "λήδανον",  # xref.follow
    "ἀποχρεόντως": "ἀποχρώντως",  # xref.follow
    "ἀρκούντως": "ἀρκεόντως",  # prec.logeion_parse
    "ἀῷος": "ἠῷος",  # xref.follow
    "ἁγεμονεύω": "ἡγεμονεύω",  # xref.follow
    "ἁμέρα": "ἡμέρα",  # xref.follow
    "ἆθος": "ἦθος",  # xref.follow
    "Ἀλέκτρα": "Ἠλέκτρα",  # xref.follow
    "ἐπειδή": "ἐπεί",  # prec.logeion_parse
    "ἔγκτασις": "ἔγκτησις",  # xref.follow
    "ἕρσα": "ἕρση",  # xref.follow
    "Ἐνδαΐς": "Ἐνδηΐς",  # xref.follow
    "Ἐρύκα": "Ἐρύκη",  # xref.follow
    "Ἑρμᾶς": "Ἑρμῆς",  # xref.follow
    "Ἰθωμάτας": "Ἰθωμήτας",  # xref.follow
    "ὀργά": "ὀργή",  # xref.follow
    "ὁμᾶλιξ": "ὁμῆλιξ",  # xref.follow
    "ὁπανίκα": "ὁπηνίκα",  # xref.follow
    "ὄρθια": "ὄρθιος",  # prec.logeion_parse
    "Ὀνάσιμος": "Ὀνήσιμος",  # xref.follow
    "Ὀνάτας": "Ὀνήτης",  # xref.follow
    "Ὁμόλα": "Ὁμόλη",  # xref.follow
    "ὑπερμάκης": "ὑπερμήκης",  # xref.follow
    "ὑπόγεως": "ὑπόγειος",  # prec.logeion_parse
}


def fold(s):
    return "".join(c for c in ud.normalize("NFD", s) if not ud.combining(c)).lower()


def new_lemma(form, lemma):
    if lemma == "μάλα":
        f = fold(form)
        if f.startswith("μαλλον"):
            return "μᾶλλον"
        if f.startswith("μαλιστ"):
            return "μάλιστα"
        return None
    return MAP.get(lemma)


def main():
    t = json.loads(TABLE.read_text(encoding="utf-8"))
    n = 0
    for k, v in t.items():
        new = new_lemma(k, v)
        if new and new != v:
            t[k] = new
            n += 1
    TABLE.write_text(dumps(dict(sorted(t.items()))) + "\n", encoding="utf-8")
    print("lookup table:", n)
    e = json.loads(EXC.read_text(encoding="utf-8"))
    n = 0
    for cls in e.values():
        for k, ls in cls.items():
            new = [new_lemma(k, x) or x for x in ls]
            if new != ls:
                cls[k] = list(dict.fromkeys(new))
                n += 1
    EXC.write_text(dumps(e) + "\n", encoding="utf-8")
    print("exception table:", n)
    for p in sorted(GOLD.glob("*.conllu")):
        out, c = [], 0
        for line in open(p, encoding="utf-8"):
            x = line.rstrip("\n").split("\t")
            if len(x) == 10 and x[0].isdigit():
                new = new_lemma(x[1], x[2])
                if new and new != x[2]:
                    misc = [m for m in x[9].split("|") if m != "_"]
                    if not any(m.startswith("ProielLemma=") for m in misc):
                        misc.append(f"ProielLemma={x[2]}")
                    misc = [m for m in misc if m != f"ProielLemma={new}"]
                    x[9] = "|".join(misc) or "_"
                    x[2] = new
                    c += 1
                    line = "\t".join(x) + "\n"
            out.append(line)
        p.write_text("".join(out), encoding="utf-8")
        print(p.name, c)


if __name__ == "__main__":
    main()
