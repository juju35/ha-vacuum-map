// `animations: false` holds a card still: its style sheet is on the card's shadow root, and only then.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

const file = readFileSync(new URL("../src/vacuum-map-card/card.js", import.meta.url), "utf8");
const END = "[...others, plStillSheet] : others;\n};";
const code = file.slice(file.indexOf("const PL_STILL"), file.indexOf(END) + END.length).replace(/^export /gm, "");

test("animations: false holds the card still, and lets it go again", () => {
  const Sheet = class {
    replaceSync(css) {
      this.css = css;
    }
  };
  const plStill = new Function("CSSStyleSheet", `${code}\nreturn plStill;`)(Sheet);
  const card = { shadowRoot: { adoptedStyleSheets: [] } };
  const still = (on) => {
    card._plStill = on;
    plStill(card);
    return card.shadowRoot.adoptedStyleSheets.map((s) => /animation: none !important; transition: none !important/.test(s.css));
  };
  assert.deepEqual(still(false), []);
  assert.deepEqual(still(true), [true]);
  assert.deepEqual(still(true), [true]);
  assert.deepEqual(still(false), []);
  plStill({ _plStill: true });
});
