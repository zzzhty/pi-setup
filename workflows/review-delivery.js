export const meta = {
  name: "review-delivery",
  description: "Review one candidate commit independently; return evidence for the lead, never merge.",
  phases: [{ title: "Inspect" }, { title: "Review" }],
};

// The caller must check the real HEAD before invoking and again before accepting.
if (typeof args?.head !== "string" || !/^[a-f0-9]{40}$/.test(args.head) ||
    typeof args?.criteria !== "string" || !args.criteria.trim()) {
  throw new Error("Supply an exact commit SHA and acceptance criteria");
}
// Models are selected by the caller, not by this setup.
for (const key of ["inspectModel", "reviewModel"]) {
  if (typeof args[key] !== "string" || !/^[^/\s]+\/[^\s]+$/.test(args[key])) {
    throw new Error(`Supply ${key} as a full provider/model reference`);
  }
}
const schema = {
  type: "object",
  properties: {
    head: { type: "string" },
    verdict: { type: "string", enum: ["PASS", "FAIL", "UNKNOWN"] },
    evidence: { type: "string" },
  },
  required: ["head", "verdict", "evidence"],
  additionalProperties: false,
};
phase("Inspect");
const inspected = await agent(`Inspect candidate ${args.head}. Read project guidance and identify relevant acceptance checks for: ${args.criteria}. Do not edit, run commands, or integrate. Report only evidence for this candidate.`, {
  model: args.inspectModel, schema, agentType: "delivery-readonly", label: "inspect",
});
const usable = (r) => r && r.head === args.head && r.verdict === "PASS" && typeof r.evidence === "string" && r.evidence.trim();
if (!usable(inspected)) {
  const failed = inspected?.head === args.head && inspected.verdict === "FAIL";
  return {
    verdict: failed ? "FAIL" : "UNKNOWN",
    head: args.head,
    reason: failed ? "Inspection reported failure" : "Inspection evidence missing, mismatched, or inconclusive",
    inspected: inspected ?? null,
  };
}
phase("Review");
const reviewed = await agent(`Independently review candidate ${args.head} against these criteria: ${args.criteria}. Read project guidance and relevant files. Do not edit, run commands, or integrate. Return a verdict and concrete evidence.`, {
  model: args.reviewModel, schema, agentType: "delivery-readonly", label: "review",
});
return {
  head: args.head,
  verdict: usable(reviewed) ? "PASS" : reviewed?.head === args.head && reviewed.verdict === "FAIL" ? "FAIL" : "UNKNOWN",
  inspected, reviewed,
  note: "Advisory only: lead must independently verify actual tests and HEAD before integration.",
};
