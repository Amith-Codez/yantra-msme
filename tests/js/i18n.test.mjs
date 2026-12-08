// @ts-check
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

test("en, hi, and mr i18n bundles share identical keys and non-empty translations", () => {
  const en = JSON.parse(readFileSync(new URL("../../public/i18n/en.json", import.meta.url), "utf8"));
  const hi = JSON.parse(readFileSync(new URL("../../public/i18n/hi.json", import.meta.url), "utf8"));
  const mr = JSON.parse(readFileSync(new URL("../../public/i18n/mr.json", import.meta.url), "utf8"));

  const enKeys = Object.keys(en).sort();
  assert.deepEqual(Object.keys(hi).sort(), enKeys);
  assert.deepEqual(Object.keys(mr).sort(), enKeys);

  for (const key of enKeys) {
    assert.ok(String(en[key]).trim().length > 0, `Empty en.${key}`);
    assert.ok(String(hi[key]).trim().length > 0, `Empty hi.${key}`);
    assert.ok(String(mr[key]).trim().length > 0, `Empty mr.${key}`);
  }
});
