import sys, time
from pathlib import Path
ROOT = Path("/media/templard/4EAE65D6AE65B6DD2/projects/Archivator_Pi")
src = (ROOT / "src/piarc_gui.py").read_text().replace("App().mainloop()",
                                                        "app = App(); app.update()")
g = {"__name__": "__main__", "__file__": str(ROOT / "src/piarc_gui.py")}
exec(compile(src, "src/piarc_gui.py", "exec"), g)
app = g["app"]
app.path.set(str(ROOT / "test_compare/text_repeated.txt"))
app.pi_len.set(1_000_000)
app.do_compress()
for _ in range(180):
    app.update()
    txt = app.log.get("1.0", "end")
    if "roundtrip" in txt:
        break
    time.sleep(1)
print(app.log.get("1.0", "end"))
app.path.set(str(ROOT / "test_compare/text_repeated.txt.piarc"))
app.do_info()
for _ in range(60):
    app.update()
    if "π-gain" in app.log.get("1.0", "end"):
        break
    time.sleep(1)
print(app.log.get("1.0", "end"))
app.destroy()
