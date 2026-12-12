/* eslint-disable no-console */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import process from "node:process";
const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

// Override these with environment variables if your project layout differs.
const iconFilePath = path.resolve(
  process.env.ICON_COMPONENT_PATH || path.join(__dirname, "Icon.jsx")
);
const srcDir = path.resolve(
  process.env.ICON_SCAN_DIR || path.resolve(__dirname, "../../../")
);
const extensions = new Set([".js", ".jsx", ".ts", ".tsx"]);
const ignoredDirectories = new Set([
  ".git",
  ".next",
  ".turbo",
  "coverage",
  "dist",
  "build",
  "node_modules",
]);

function fail(message) {
  console.error(`\x1b[31mError:\x1b[0m ${message}`);
  process.exit(1);
}

function stripLineComments(source) {
  return source
    .split("\n")
    .map((line) => {
      let searchFrom = 0;
      while (searchFrom < line.length) {
        const idx = line.indexOf("//", searchFrom);
        if (idx === -1) return line;
        if (idx === 0 || line[idx - 1] !== ":") {
          return `${line.slice(0, idx)}${" ".repeat(line.length - idx)}`;
        }
        searchFrom = idx + 2;
      }
      return line;
    })
    .join("\n");
}

function stripComments(source) {
  // Keep line breaks and character positions stable for accurate diagnostics.
  const withoutBlockComments = source.replace(/\/\*[\s\S]*?\*\//g, (match) =>
    match.replace(/[^\n]/g, " ")
  );
  return stripLineComments(withoutBlockComments);
}

function getLineAndColumn(source, index) {
  const before = source.slice(0, index);
  const line = before.split("\n").length;
  const lastNewline = before.lastIndexOf("\n");
  return { line, column: index - lastNewline };
}

function report(filePath, source, index, message) {
  const { line, column } = getLineAndColumn(source, index);
  console.error(
    `\x1b[31mError:\x1b[0m ${message} in \x1b[36m${path.relative(srcDir, filePath)}:${line}:${column}\x1b[0m`
  );
}

function extractValidIconNames(source) {
  const headerMatch = /\bconst\s+iconMap\s*=\s*\{/.exec(source);
  const bodyStart = headerMatch
    ? headerMatch.index + headerMatch[0].length
    : -1;
  const bodyEnd = bodyStart !== -1 ? source.indexOf("\n};", bodyStart) : -1;
  if (bodyStart === -1 || bodyEnd === -1) {
    fail(`Could not find "const iconMap = { ... }" in ${iconFilePath}`);
  }

  const mapBody = source.slice(bodyStart, bodyEnd);
  const validNames = new Set();
  const keyRegex = /^(?:([A-Za-z_$][\w$-]*)|(["'])([^"']+)\2)\s*:/;
  for (const rawLine of mapBody.split("\n")) {
    const match = keyRegex.exec(rawLine.trim());
    if (match) {
      validNames.add(match[1] || match[3]);
    }
  }

  if (validNames.size === 0) {
    fail(`No icon names were extracted from iconMap in ${iconFilePath}`);
  }
  return validNames;
}

function readBalancedExpression(source, openBraceIndex) {
  let depth = 0;
  let quote = null;
  let escaped = false;
  for (let i = openBraceIndex; i < source.length; i += 1) {
    const char = source[i];
    const quoteState = updateQuoteState(char, quote, escaped);
    quote = quoteState.quote;
    escaped = quoteState.escaped;
    if (quoteState.wasQuoted) continue;
    if (char === "{") depth += 1;
    else if (char === "}" && --depth === 0)
      return { text: source.slice(openBraceIndex + 1, i), end: i + 1 };
  }
  return null;
}

function updateQuoteState(char, quote, escaped) {
  if (quote) {
    if (escaped) return { quote, escaped: false, wasQuoted: true };
    if (char === "\\") return { quote, escaped: true, wasQuoted: true };
    return {
      quote: char === quote ? null : quote,
      escaped: false,
      wasQuoted: true,
    };
  }
  if (char === "'" || char === '"' || char === "`")
    return { quote: char, escaped: false, wasQuoted: true };
  return { quote: null, escaped: false, wasQuoted: false };
}

function validateIconTag(
  filePath,
  originalSource,
  source,
  tagStart,
  tagText,
  validNames
) {
  const nameMatch = /\bname\s*=\s*/.exec(tagText);
  if (!nameMatch) return false;
  const valueStart = nameMatch.index + nameMatch[0].length;
  const remaining = tagText.slice(valueStart);
  const reportAt = (offset, message) =>
    report(filePath, originalSource, tagStart + valueStart + offset, message);
  const checkName = (name, offset = 0) => {
    if (validNames.has(name)) return false;
    reportAt(
      offset,
      `Invalid Icon name "${name}". Use a name defined in iconMap`
    );
    return true;
  };
  const quotedValue = parseQuotedValue(remaining);
  if (quotedValue) return checkName(quotedValue.name);
  if (!remaining.startsWith("{")) {
    reportAt(0, "Icon name must be a quoted string or a JSX expression");
    return true;
  }
  const expression = readBalancedExpression(remaining, 0);
  if (!expression) {
    reportAt(0, "Unable to parse Icon name expression");
    return true;
  }
  return validateExpression(expression.text.trim(), reportAt, checkName);
}

function parseQuotedValue(text) {
  const match = /^(?:"([^"]*)"|'([^']*)')/.exec(text);
  return match ? { name: match[1] ?? match[2] } : null;
}

function validateExpression(text, reportAt, checkName) {
  const literal = parseCompleteLiteral(text);
  if (literal !== null) return checkName(literal);
  const qIdx = text.indexOf("?");
  const colonIdx = text.lastIndexOf(":");
  if (qIdx !== -1 && colonIdx > qIdx)
    return validateTernaryBranches(text, qIdx, colonIdx, reportAt, checkName);
  const fallback = /\|\|\s*(?:"([^"]*)"|'([^']*)')/.exec(text);
  return fallback
    ? checkName(fallback[1] ?? fallback[2], fallback.index)
    : false;
}

function parseCompleteLiteral(text) {
  const match = /^(?:"([^"]*)"|'([^']*)')$/.exec(text);
  return match ? (match[1] ?? match[2]) : null;
}

function validateTernaryBranches(text, qIdx, colonIdx, reportAt, checkName) {
  const branches = [text.slice(qIdx + 1, colonIdx), text.slice(colonIdx + 1)];
  const offsets = [qIdx + 1, colonIdx + 1];
  let hasError = false;
  branches.forEach((branch, index) => {
    const literal = parseCompleteLiteral(branch.trim());
    if (literal !== null && checkName(literal, offsets[index])) hasError = true;
  });
  return hasError;
}

function scanFile(filePath, validNames) {
  const originalSource = fs.readFileSync(filePath, "utf8");
  const source = stripComments(originalSource);
  let hasError = false;
  // This checks Icon component tags, not IconButton or similarly named components.
  const iconTagRegex = /<Icon\b(?=[\s/>])([\s\S]*?)(?:\/?>)/g;
  let tagMatch;
  while ((tagMatch = iconTagRegex.exec(source)) !== null) {
    const tagText = tagMatch[0];
    if (
      validateIconTag(
        filePath,
        originalSource,
        source,
        tagMatch.index,
        tagText,
        validNames
      )
    ) {
      hasError = true;
    }
  }
  return hasError;
}

function scanDirectory(directory, validNames) {
  const entries = readDirectoryEntries(directory);
  return entries.reduce((hasError, entry) => {
    if (shouldSkipDirectory(entry)) return hasError;
    if (entry.isDirectory())
      return (
        scanDirectory(path.join(directory, entry.name), validNames) || hasError
      );
    return scanEntryFile(directory, entry, validNames) || hasError;
  }, false);
}

function readDirectoryEntries(directory) {
  try {
    return fs.readdirSync(directory, { withFileTypes: true });
  } catch (error) {
    fail(`Cannot read scan directory "${directory}": ${error.message}`);
  }
}

function shouldSkipDirectory(entry) {
  return (
    entry.isDirectory() &&
    (entry.name.startsWith(".") || ignoredDirectories.has(entry.name))
  );
}

function scanEntryFile(directory, entry, validNames) {
  if (!extensions.has(path.extname(entry.name))) return false;
  const filePath = path.join(directory, entry.name);
  if (
    [iconFilePath, __filename].some(
      (file) => path.resolve(filePath) === path.resolve(file)
    )
  )
    return false;
  return scanFile(filePath, validNames);
}

if (!fs.existsSync(iconFilePath)) {
  fail(
    `Icon component not found: ${iconFilePath}. Set ICON_COMPONENT_PATH if needed.`
  );
}
if (!fs.existsSync(srcDir) || !fs.statSync(srcDir).isDirectory()) {
  fail(`Source directory not found: ${srcDir}. Set ICON_SCAN_DIR if needed.`);
}

console.log(`Checking Icon usages under: ${srcDir}`);
console.log(`Using icon map from: ${iconFilePath}`);
const validNames = extractValidIconNames(fs.readFileSync(iconFilePath, "utf8"));
console.log(`Loaded ${validNames.size} valid icon names.`);

const hasError = scanDirectory(srcDir, validNames);
if (hasError) {
  console.error(
    "\x1b[31mIcon validation failed. Replace invalid names with keys available in iconMap.\x1b[0m"
  );
  process.exit(1);
}
console.log("\x1b[32mAll statically checkable Icon names are valid.\x1b[0m");
