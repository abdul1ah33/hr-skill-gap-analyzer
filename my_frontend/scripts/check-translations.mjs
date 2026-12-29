// npm run check:translations — every text passed to t() needs an Arabic translation
import { execSync } from "node:child_process";
import { readFileSync } from "node:fs";
import ts from "typescript";

const arabic = JSON.parse(readFileSync("src/locales/ar.json", "utf8"));
const PLURALS = ["zero", "one", "two", "few", "many", "other"];
const files = execSync("git ls-files -co --exclude-standard src").toString().split("\n").filter((f) => /\.tsx?$/.test(f));
const missing = new Set();

const isTranslated = (text) => text in arabic || PLURALS.every((form) => `${text}_${form}` in arabic);

function check(node) {
  if (ts.isStringLiteralLike(node)) {
    if (!isTranslated(node.text)) missing.add(node.text);
  } else if (ts.isConditionalExpression(node)) {
    check(node.whenTrue);
    check(node.whenFalse);
  } else if (ts.isBinaryExpression(node)) {
    check(node.right);
  }
}

for (const file of files) {
  const source = ts.createSourceFile(file, readFileSync(file, "utf8"), ts.ScriptTarget.Latest, true);
  const visit = (node) => {
    if (ts.isCallExpression(node) && node.expression.getText(source) === "t" && node.arguments[0]) check(node.arguments[0]);
    ts.forEachChild(node, visit);
  };
  visit(source);
}

if (missing.size) {
  console.error(`${missing.size} texts have no Arabic translation in src/locales/ar.json:`);
  for (const text of missing) console.error(`  ${text}`);
  process.exit(1);
}
console.log("Every text has an Arabic translation.");
