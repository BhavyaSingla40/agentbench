import { expect, test } from "vitest";
import { fmt, errorText } from "../src/services";
test("unmeasured values have a distinct display", () => {
  expect(fmt(null)).toBe("—");
  expect(fmt(0)).toBe("0");
});
test("renders field errors from FastAPI", () => {
  expect(
    errorText({
      response: {
        data: { detail: [{ loc: ["body", "email"], msg: "invalid" }] },
      },
    }),
  ).toBe("body.email invalid");
});
