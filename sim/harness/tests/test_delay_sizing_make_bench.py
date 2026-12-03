"""delay-sizing takes its bench body from the delay-sanity template (#324).

`sim/delay-sizing/make_bench.py` once carried its own copy of the stimulus
(the sources, the delay-line instance and the nine tap loads) as a Python
string, so a clock, bias or load edit to
`sim/delay-sanity/decks/dl_bench.body.spice` left the sizing bench comparing
its candidates under the old conditions. The body is now read from that one
template with `@PERIOD@`/`@HALF@` filled in. The 15 active statements are
pinned here to the ones both benches have always run, so a change to the
shared stimulus fails this suite instead of passing silently. Nothing here
simulates.
"""

import importlib.util
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(os.path.dirname(HERE))
MAKE_BENCH = os.path.join(SIM, "delay-sizing", "make_bench.py")
TEMPLATE = os.path.join(SIM, "delay-sanity", "decks", "dl_bench.body.spice")

_SPEC = importlib.util.spec_from_file_location("delay_sizing_make_bench", MAKE_BENCH)
make_bench = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(make_bench)

VARIANTS = ("base", "a", "b")
FREQS = ("500MHz", "1GHz")
XDL = "XDL in vbp vc t0 t1 t2 t3 t4 t5 t6 t7 t8 vdd 0 delay_line"


def active(text):
    """The SPICE statements of `text`: every line that is neither blank nor a comment."""
    return [ln for ln in text.splitlines() if ln.strip() and not ln.startswith("*")]


def stimulus(period, half):
    """The stimulus, bias and tap loads of the delay-line bench, at one timing."""
    return [
        "Vdd vdd 0 1.2",
        "VC vc 0 0.6",
        "BVBP vbp 0 V=V(vdd)-V(vc)",
        f"Vck ck 0 PULSE(0 1 0.5n 30p 30p {half} {period})",
        "Bin in 0 V=V(vdd)*V(ck)",
        XDL,
    ] + [f"C{k} t{k} 0 20f" for k in range(9)]


def generate(variant, freq, out, *extra):
    """Run the generator for one deck from inside `out`, a directory unrelated
    to the generator, so the template has to be found relative to the file."""
    argv, cwd = sys.argv, os.getcwd()
    os.makedirs(out, exist_ok=True)
    sys.argv = [
        "make_bench.py",
        "--variant",
        variant,
        "--freq",
        freq,
        "--vth",
        "0.6",
        "--out",
        out,
        *extra,
    ]
    try:
        os.chdir(out)
        make_bench.main()
    finally:
        os.chdir(cwd)
        sys.argv = argv


def read_deck(out, tag):
    with open(os.path.join(out, "decks", f"dl_{tag}.spice"), encoding="utf-8") as fh:
        return fh.read()


class BodyIsTheSanityTemplate(unittest.TestCase):
    def test_body_is_the_template_with_the_timing_filled_in(self):
        with open(TEMPLATE, encoding="utf-8") as fh:
            template = fh.read()
        self.assertIn("@PERIOD@", template)
        self.assertIn("@HALF@", template)
        for freq in FREQS:
            period, half = make_bench.FREQ[freq]
            with self.subTest(freq=freq):
                body = make_bench.body(period, half)
                self.assertEqual(
                    body, template.replace("@PERIOD@", period).replace("@HALF@", half)
                )
                self.assertNotIn("@", body)

    def test_active_statements_are_the_stimulus_both_benches_always_ran(self):
        for freq in FREQS:
            period, half = make_bench.FREQ[freq]
            with self.subTest(freq=freq):
                self.assertEqual(
                    active(make_bench.body(period, half)), stimulus(period, half)
                )


class GeneratedDecks(unittest.TestCase):
    def test_every_deck_ends_with_the_shared_body(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "gen")
            for variant in VARIANTS:
                for freq in FREQS:
                    tag = f"{variant}_{freq}"
                    with self.subTest(tag=tag):
                        generate(variant, freq, out)
                        statements = active(read_deck(out, tag))
                        period, half = make_bench.FREQ[freq]
                        self.assertEqual(statements[-15:], stimulus(period, half))
                        self.assertEqual(statements.count(XDL), 1)

    def test_b_scale_changes_only_the_variant_cell(self):
        with tempfile.TemporaryDirectory() as tmp:
            decks = {}
            for scale in ("2", "4"):
                generate(
                    "b", "1GHz", os.path.join(tmp, f"gen{scale}"), "--b-scale", scale
                )
                decks[scale] = active(
                    read_deck(os.path.join(tmp, f"gen{scale}"), "b_1GHz")
                )
            self.assertEqual(decks["2"][-15:], decks["4"][-15:])
            self.assertNotEqual(decks["2"][:-15], decks["4"][:-15])


if __name__ == "__main__":
    unittest.main()
