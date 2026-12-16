"""Aggregate reporting must preserve page counts and omit private detail."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from anything_plays.control_playground import ControlPlayground
from anything_plays.layout_probes import PROBE_RECIPES
from anything_plays.profile_comparison import compare_profiles, compare_probe_pages
from anything_plays.settings_defaults import DEFAULT
from anything_plays.system_profiles import default_for
from anything_plays.tracking_diagnostic_report import build_report, export_report, FORMAT


def models():
    profile = default_for("gba", DEFAULT)
    names = list(profile["mapping"])
    profile["shuffle_enabled"] = False
    left = dict(profile, zones={n:[i*.08,.1,i*.08+.04,.2] for i,n in enumerate(names)})
    right = dict(profile, zones={n:[i*.08,.5,i*.08+.04,.6] for i,n in enumerate(names)},
                 press_confirmation_frames=5)
    return ControlPlayground("gba", left), ControlPlayground("gba", right)


class DiagnosticReportTests(unittest.TestCase):
    def test_all_pages_match_individual_comparisons(self):
        a,b=models()
        pages=compare_probe_pages(a,b,0)
        self.assertGreater(len(pages),1)
        self.assertEqual(pages,tuple(compare_profiles(a,b,PROBE_RECIPES[0],probe_page=i)
                                     for i in range(1,len(pages)+1)))
        report=build_report(pages,"gba")
        self.assertEqual(report["observations"],sum(len(p.rows) for p in pages))
        self.assertEqual(report["different_observations"],sum(p.different_steps for p in pages))
        self.assertEqual(report["probe"]["sampled_positions"],len(pages[0].probe_plan.points))
        self.assertEqual(report["probe"]["sampled_positions"],report["probe"]["total_positions"])
        self.assertEqual(report["pages"],list(range(1,len(pages)+1)))
        self.assertEqual(len(report["coverage"]),4)
        self.assertTrue(report["coverage"][0]["actions"])
        self.assertFalse(report["coverage"][1]["actions"])
        for port in report["coverage"]:
            for entry in port["actions"]:
                self.assertGreaterEqual(entry["candidate"],entry["confirmed"])

    def test_partial_report_distinguishes_sampled_from_planned(self):
        a,b=models()
        result=compare_profiles(a,b,PROBE_RECIPES[0])
        report=build_report((result,),"gba")
        self.assertEqual(report["probe"]["sampled_positions"],10)
        self.assertGreater(report["probe"]["total_positions"],10)
        self.assertEqual(report["pages"],[1])

    def test_no_witness_plan_reports_idle_and_unavailable(self):
        a,b=models()
        pages=compare_probe_pages(a,b,1)
        report=build_report(pages,"gba")
        self.assertEqual(report["observations"],1)
        self.assertEqual(report["probe"]["sampled_positions"],0)
        self.assertEqual(report["probe"]["unavailable_layout_count"],2)

    def test_invalid_and_duplicate_scopes_rejected(self):
        a,b=models()
        result=compare_profiles(a,b,PROBE_RECIPES[0])
        fixed=compare_profiles(a,b,"Grid sweep")
        for rows in ((),(result,result),(result,fixed),(result,)*9):
            with self.subTest(length=len(rows)),self.assertRaises(ValueError):
                build_report(rows,"gba")
        with self.assertRaises(ValueError):
            build_report((result,),"private-path")

    def test_export_is_allowlisted_and_never_overwrites(self):
        a,b=models()
        pages=compare_probe_pages(a,b,0)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"diagnostics.apreport.json"
            expected=export_report(path,pages,"gba")
            raw=path.read_bytes()
            self.assertEqual(json.loads(raw),expected)
            self.assertEqual(expected["format"],FORMAT)
            self.assertEqual(set(expected),{"format","version","system","scope","pages","probe",
                "observations","different_observations","port_differences","suppressed","coverage"})
            for forbidden in (b'"positions"',b'"profile"',b'"mapping"',b'"name"',b'"path"'):
                self.assertNotIn(forbidden,raw)
            with self.assertRaises(FileExistsError):
                export_report(path,pages,"gba")
            self.assertEqual(path.read_bytes(),raw)

    def test_failed_export_cleans_new_file(self):
        a,b=models()
        result=compare_profiles(a,b,"Grid sweep")
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"report.apreport.json"
            with patch("anything_plays.tracking_diagnostic_report.os.fsync",
                       side_effect=OSError("disk failure")):
                with self.assertRaises(OSError):
                    export_report(path,(result,),"gba")
            self.assertFalse(path.exists())


class DiagnosticReportTkTests(unittest.TestCase):
    def test_real_comparison_all_pages_export_and_selection_invalidation(self):
        import tkinter as tk
        from tkinter import ttk
        from types import SimpleNamespace
        from anything_plays.ui_profile_comparison import show_profile_comparison
        try:
            root=tk.Tk()
        except tk.TclError as exc:
            if os.environ.get("AP_REQUIRE_TK")=="1":
                raise
            self.skipTest(str(exc))
        self.addCleanup(root.destroy)
        errors=[]
        root.report_callback_exception=lambda *args: errors.append(args)
        a,b=models()
        app=SimpleNamespace(preferences_path="preferences.json",THEMES={},
                            system_key=SimpleNamespace(get=lambda:"gba"),_closing=False)
        with patch("anything_plays.ui_profile_comparison.snapshot_playground",return_value=a), \
                patch("anything_plays.ui_profile_comparison.NamedPresetStore") as store:
            store.return_value.list.return_value=("Alternative",)
            store.return_value.get.return_value={"profile":b.profile}
            win=show_profile_comparison(app,root)
            def descendants(w):
                for child in w.winfo_children():
                    yield child
                    yield from descendants(child)
            widgets=list(descendants(win))
            combos=[w for w in widgets if isinstance(w,ttk.Combobox)]
            buttons={w.cget("text"):w for w in widgets if isinstance(w,ttk.Button)}
            self.assertTrue(buttons["All pages report"].instate(["disabled"]))
            self.assertTrue(buttons["Report"].instate(["disabled"]))
            combos[2].set(PROBE_RECIPES[0])
            buttons["All pages report"].invoke()
            report_win=win._tracking_report
            self.assertTrue(report_win.winfo_exists())
            export=next(w for w in descendants(report_win)
                        if isinstance(w,ttk.Button) and w.cget("text")=="Export report…")
            with tempfile.TemporaryDirectory() as tmp:
                path=Path(tmp)/"report.apreport.json"
                with patch("anything_plays.ui_tracking_diagnostic_report.filedialog.asksaveasfilename",
                           return_value=str(path)):
                    export.invoke()
                report=json.loads(path.read_bytes())
                self.assertGreater(len(report["pages"]),1)
                self.assertEqual(report["probe"]["sampled_positions"],report["probe"]["total_positions"])
            combos[2].set("Grid sweep")
            self.assertFalse(report_win.winfo_exists())
            buttons["Run comparison"].invoke()
            buttons["Report"].invoke()
            self.assertTrue(win._tracking_report.winfo_exists())
            self.assertEqual(errors,[])
            win.destroy()


if __name__=="__main__":
    unittest.main()
