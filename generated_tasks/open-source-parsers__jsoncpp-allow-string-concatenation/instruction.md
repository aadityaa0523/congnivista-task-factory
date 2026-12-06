# Adjacent string literal concatenation in the reader

## Background
The reader built by `Json::CharReaderBuilder` accepts several relaxed JSON dialects, but it cannot read string literals written next to each other, as C does (`"abc" "def"`). That style lets long strings in hand-edited config files be split across lines. This task adds an opt-in setting. When it is on, adjacent string literals are read as one string. When it is off, nothing changes.

## Public interface
- Header `include/json/reader.h`, class `Json::CharReaderBuilder`. Add a new settings key to `settings_`:
  - `"allowStringConcatenation"`: bool. Default `false`.
  - `CharReaderBuilder::setDefaults(Json::Value*)` sets it to `false`.
  - `CharReaderBuilder::strictMode(Json::Value*)` sets it to `false`.
  - `CharReaderBuilder::ecma404Mode(Json::Value*)` sets it to `false`.
  - `CharReaderBuilder::validate(Json::Value*) const` accepts the key as valid. It must not be reported in `invalid`, and `validate(nullptr)` still returns `true` when the key is present.
- `CharReaderBuilder::newCharReader()` reads the key with `asBool()`. A missing key (null) counts as `false`.
- There are no other public API changes.

In the rules below, "parse" means `CharReader::parse(begin, end, &root, &errs)` on a reader made by `newCharReader()`. "Whitespace" means only the four JSON whitespace bytes: space, tab (`\t`), CR (`\r`) and LF (`\n`). A "string literal" is a double-quoted string, or a single-quoted string when `allowSingleQuotes` is true.

## Required behaviour
R1. `CharReaderBuilder` defaults contain `"allowStringConcatenation": false`. `setDefaults`, `strictMode` and `ecma404Mode` each set it to `false`. `validate` treats it as a known key.

R2. When `allowStringConcatenation` is false, parsing behaves exactly as before. For example, `["a" "b"]` makes parse return `false`, as it does today (missing `,` or `]`).

R3. When it is true, two or more string literals in a value position, separated by zero or more whitespace bytes and nothing else, are read as one string value. Its content is the decoded pieces joined in source order. `["a" "b" "c"]` parses to an array of size 1 holding `"abc"`. `["a"\n\t"b", "c"]` parses to `["ab","c"]`. `"a""b"` (no whitespace) parses to `"ab"`. Concatenation also works for object member values: `{"k": "x" "y"}` gives member `k` = `"xy"`.

R4. A root document can be a concatenated string: `"x"   "y"` parses to the string `"xy"`. With `failIfExtra` true, that document still parses successfully (returns `true`). If a non-string token follows the concatenated string (for example `"x" "y" 1`), `failIfExtra` reports it as before.

R5. Object keys concatenate too. `{"a" "b": 1}` parses to an object with exactly one member, named `"ab"`, whose value is `1`. The `:` must follow the last piece.

R6. Only whitespace may separate pieces. If anything else comes between two string literals, including a comment (`/*...*/` or `//...`), concatenation stops at the first literal. The next literal is then a separate token, handled by the existing rules. With `allowComments` true, `["a" /*c*/ "b"]`, `["a" // c\n "b"]` and `{"a" /*c*/ "b": 1}` all make parse return `false`.

R7. Each piece is escape-decoded on its own before joining. `["a\n" "A"]` gives the 3-byte string `a`, LF, `A`. A `\u` high surrogate at the end of one piece is never paired with a `\u` low surrogate at the start of the next. `["\ud83d" "\ude00"]` makes parse return `false`, just as `["\ud83d"]` does. If any piece has an invalid escape or a control character, parse returns `false`.

R8. When `allowSingleQuotes` is true, quote styles can be mixed: `["a" 'b']` and `['a' "b"]` both give `["ab"]`, and `{'a' "b": 1}` gives member `"ab"`. When `allowSingleQuotes` is false, a single-quoted piece is an error as before: `["a" 'b']` makes parse return `false`.

R9. Empty pieces are allowed. `["" ""]` gives `[""]`, `["a" ""]` gives `["a"]`, and `["" "a"]` gives `["a"]`.

R10. For a concatenated string value, `getOffsetStart()` is the byte offset of the opening quote of the first piece. `getOffsetLimit()` is one past the closing quote of the last piece. For `["ab"  "cd"]`, the element has offset start 1 and offset limit 11. The array has offset start 0 and offset limit 12.

R11. With `rejectDupKeys` true, duplicate-key detection uses the joined key. `{"a" "b": 1, "ab": 2}` and `{"ab": 1, "a" "b": 2}` both make parse return `false`. `{"a" "b": 1, "ba": 2}` parses successfully.

R12. Concatenation only joins string literals. A string followed by a non-string token works as before: `["a" 1]`, `["a" true]` and `["a" null]` make parse return `false`. A non-string followed by a string (`[1 "a"]`) also fails as before. In `{"a": "b" "c" "d": 1}`, the value `"b" "c" "d"` is read as `"bcd"`, and the following `:` makes parse return `false`. If a later piece is unterminated (`["a" "b`), parse returns `false`.

R13. When the setting is true, a document with no adjacent string literals gives the same results as with the setting false: the same parse() return value, the same values, the same offsets and the same comment placement. In particular, whitespace and comments after a string that is not followed by another string literal are handled exactly as before. With `collectComments`, `["a", // c\n "b"]` attaches `// c` as `commentAfterOnSameLine` to the first element.

## Compatibility
The new key defaults to `false`, and `strictMode`/`ecma404Mode` set it to `false`. Until a user turns it on, every existing document parses byte-for-byte the same: same values, offsets, comments, return values and error output. The legacy `Json::Reader` class does not change.

## Examples
- Settings `allowStringConcatenation = true`. Input `["hello, " "world", "x"]` → parse returns `true`. Root is `["hello, world","x"]` (size 2).
- Settings `allowStringConcatenation = true`, `failIfExtra = true`. Input `"x"   "y"` → parse returns `true`, root is the string `"xy"`.
- Settings `allowStringConcatenation = true`. Input `{"a" "b": 1}` → parse returns `true`. Root has one member, `"ab": 1`.
- Default settings. Input `["a" "b"]` → parse returns `false`.
