import { expect } from "chai";
import { execSync } from "child_process";
import { writeFileSync, unlinkSync } from "fs";
import { resolve } from "path";

const PYTHON = "python3";
const SCRIPT = resolve(__dirname, "../../tools/verify_wave4_structural.py");

// Helper to run the script with a temporary JSON file
function runScript(jsonObj) {
  const tmpPath = resolve(__dirname, "tmp_wave4.json");
  writeFileSync(tmpPath, JSON.stringify(jsonObj));
  try {
    const output = execSync(`${PYTHON} ${SCRIPT} ${tmpPath}`, { encoding: "utf8" });
    return { stdout: output, error: null };
  } catch (e) {
    return { stdout: e.stdout?.toString() ?? "", error: e };
  } finally {
    try {
      unlinkSync(tmpPath);
    } catch (_) {}
  }
}

describe("verify_wave4_structural.py generic validation", () => {
  const validAddress = "0x7E5F4552091A69125d5DfCb7b8C2659029395Bdf";
  const validTx = "0x" + "11".repeat(32);
  const baseObj = {
    payment_tx_hash: validTx,
    base_payout_address: validAddress,
    contributor_github: "alice",
  };

  it("accepts a valid generic Wave‑4 submission", () => {
    const { stdout, error } = runScript(baseObj);
    expect(error).to.be.null;
    expect(stdout).to.match(/OK:/);
  });

  it("rejects an invalid base payout address (wrong length)", () => {
    const bad = { ...baseObj, base_payout_address: "0x123" };
    const { stdout, error } = runScript(bad);
    expect(error).to.not.be.null;
    expect(stdout).to.match(/must be a 42-character 0x EVM address/);
  });

  it("rejects an invalid base payout address (missing 0x)", () => {
    const bad = { ...baseObj, base_payout_address: "7E5F4552091A69125d5DfCb7b8C2659029395Bdf" };
    const { stdout, error } = runScript(bad);
    expect(error).to.not.be.null;
    expect(stdout).to.match(/must be a 42-character 0x EVM address/);
  });
});
