#!/usr/bin/env python3
"""Loading settings saved by QuartzInk 1.1 must not turn on power double-click.

QuartzInk 1.1 showed the double-click setting only on the X4 Pro but saved its
Frontlight default on every board. CrossPoint now offers double-click on the
X3 and Picco too, where it defaults to Ignore; a saved but never-chosen
Frontlight there would make every short power press wait for a second one.
This compiles the real loading lines from CrossPointSettings::fromJson against
a minimal JSON stand-in and checks each upgrade case.
"""

import pathlib
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
source = (ROOT / "src/CrossPointSettings.cpp").read_text()
start = source.index("  const uint8_t legacyDoublePwrBtn =")
end = source.index("  if (BoardConfig::hasHomeKey() && doc[\"homeButtonLongPressAction\"]", start)
loading = source[start:end]
assert "doublePwrBtnShown" in loading, "the one-time reset is missing from fromJson"
assert 'doc["doublePwrBtnShown"] = true;' in source, "toJson must mark files saved by this build"

harness = r"""
#include <cassert>
#include <cstdint>
#include <map>
#include <string>

struct Value {
  bool present = false;
  uint8_t value = 0;
  bool isNull() const { return !present; }
  uint8_t operator|(uint8_t fallback) const { return present ? value : fallback; }
};
struct Doc {
  std::map<std::string, uint8_t> values;
  Value operator[](const char* key) const {
    const auto it = values.find(key);
    return it == values.end() ? Value{} : Value{true, it->second};
  }
};

enum : uint8_t { IGNORE = 0, PWR_FRONTLIGHT = 10, SHORT_PWRBTN_COUNT = 20 };
static uint8_t boardDefault = IGNORE;
static uint8_t defaultDoublePwrBtn() { return boardDefault; }

struct Loaded {
  uint8_t doublePwrBtn;
  bool resave;
};
static Loaded load(const Doc& doc) {
  auto clamp = [](uint8_t val, uint8_t maxVal, uint8_t def) -> uint8_t { return val < maxVal ? val : def; };
  uint8_t doublePwrBtn = 0;
  bool needsResave = false;
LOADING
  return {doublePwrBtn, needsResave};
}

int main() {
  // X3 / Picco (default Ignore).
  boardDefault = IGNORE;
  Loaded r = load(Doc{{{"doublePwrBtn", PWR_FRONTLIGHT}}});  // Saved by QuartzInk 1.1.
  assert(r.doublePwrBtn == IGNORE && r.resave);
  r = load(Doc{{{"doublePwrBtn", PWR_FRONTLIGHT}, {"doublePwrBtnShown", 1}}});  // A choice made in this build.
  assert(r.doublePwrBtn == PWR_FRONTLIGHT && !r.resave);
  r = load(Doc{{{"doublePwrBtn", IGNORE}}});  // Already off: nothing to rewrite.
  assert(r.doublePwrBtn == IGNORE && !r.resave);
  r = load(Doc{});  // Fresh install.
  assert(r.doublePwrBtn == IGNORE && !r.resave);
  // X4 Pro (default Frontlight): its saved choice was visible, so it stays.
  boardDefault = PWR_FRONTLIGHT;
  r = load(Doc{{{"doublePwrBtn", PWR_FRONTLIGHT}}});
  assert(r.doublePwrBtn == PWR_FRONTLIGHT && !r.resave);
  r = load(Doc{{{"doublePwrBtn", IGNORE}}});
  assert(r.doublePwrBtn == IGNORE && !r.resave);
  return 0;
}
""".replace("LOADING", loading)

with tempfile.TemporaryDirectory() as tmp:
    cpp = pathlib.Path(tmp) / "migration.cpp"
    exe = pathlib.Path(tmp) / "migration"
    cpp.write_text(harness)
    subprocess.run(["c++", "-std=c++17", "-Wall", "-Wextra", "-Werror", str(cpp), "-o", str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
print("Passed: settings from QuartzInk 1.1 keep double-click off on the X3 and Picco, and choices made now are kept")
