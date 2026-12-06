# Per-string and per-key length limits

## Background

`Json::CharReaderBuilder` can already limit nesting depth (`stackLimit`), but it has no way to limit the size of individual strings. Without that limit, one huge string value or object key in untrusted input gets fully decoded and stored. This task adds two optional settings. One limits the decoded byte length of string **values** and the other limits the decoded byte length of object **keys**. A parse that breaks either limit fails with a positioned error.

## Public interface

No new C++ declarations are needed. The feature is configured through `Json::CharReaderBuilder::settings_` (header `include/json/reader.h`, namespace `Json`), which you can reach through `builder["..."]`:

| Settings key | Type | Default | Meaning |
|---|---|---|---|
| `"maxStringLength"` | unsigned integer | `0` | Maximum decoded byte length of a string **value**. `0` means unlimited. |
| `"maxKeyLength"` | unsigned integer | `0` | Maximum decoded byte length of an object **key**. `0` means unlimited. |

`CharReaderBuilder::setDefaults()` sets both keys to `0`. `CharReaderBuilder::strictMode()` and `CharReaderBuilder::ecma404Mode()` do not change either key.

`CharReaderBuilder::validate(Json::Value* invalid) const` accepts both keys as known settings when their values are valid:
- **Valid:** `null`, or a number with an integral value in `[0, 4294967295]`. The number can be stored as a signed int, an unsigned int, or a real with no fractional part, such as `5.0`. A null or missing key counts as `0`.
- **Invalid:** anything else, such as negative numbers, numbers with a fractional part, numbers above 4294967295, strings, booleans, arrays and objects.

## Required behaviour

R1. Both settings default to `0` (unlimited). `setDefaults()` stores `0` for both keys, and `strictMode()` and `ecma404Mode()` leave them unchanged. A key that is missing or `null` is treated as `0`.

R2. If `"maxStringLength"` or `"maxKeyLength"` holds an invalid value (see Public interface), `validate(nullptr)` returns `false`. `validate(&inv)` returns `false` and sets `inv[key]` to the offending value for each invalid key. Valid values for these keys do not appear in `inv`. Validation of all other keys is unchanged.

R3. If either key holds an invalid value, `CharReaderBuilder::newCharReader()` throws `Json::RuntimeError` (a `std::exception`), even when the other key is valid.

R4. Length means the number of UTF-8 bytes in the string **after** escape decoding, not the number of source characters. Examples, where the JSON source text is written as it appears in the input bytes:
- The 6-character escape sequence backslash, `u`, `00e9` (that is, the JSON source `"é"`, 8 bytes including quotes) decodes to U+00E9, so its length is 2.
- The escape `"\n"` (backslash, `n`) has length 1.
- The surrogate-pair escape `"😀"` (two 6-character escapes, 14 source bytes including quotes) decodes to U+1F600, so its length is 4.
- U+00E9 written directly as the raw UTF-8 bytes `0xC3 0xA9` (4 source bytes including quotes) has length 2.
- `""` has length 0.

R5. When `maxStringLength` is N > 0, a string value with length L makes the parse fail only if L > N. L == N is accepted. This covers every string **value**: the root value, array elements and object member values at any nesting depth. With `allowSingleQuotes`, single-quoted string values are included and measured the same way.

R6. When `maxKeyLength` is K > 0, an object key with length L makes the parse fail only if L > K. This covers string keys (double-quoted, or single-quoted with `allowSingleQuotes`) at any depth. With `allowNumericKeys`, a numeric key is measured by the length of the key string it produces. For example, the key `12345` becomes `"12345"`, which has length 5.

R7. The two limits are independent. `maxStringLength` never applies to object keys, and `maxKeyLength` never applies to string values. For example, with `maxStringLength = 2` and `maxKeyLength = 0`, `{"longkey":"ab"}` parses successfully.

R8. When a limit is broken:
- `CharReader::parse()` returns `false` and fills `errs` (if not null) with a non-empty string.
- `getStructuredErrors()` is non-empty, and its first entry covers the offending token.
- For a quoted string or key, `offset_start` is the byte offset of the opening quote and `offset_limit` is one past the closing quote. These are offsets in the source text, so escape sequences count by their source length.
- For a numeric key, the offsets cover the number token.
- Offsets follow the same convention as other structured errors: byte offsets from the start of the parsed input.

R9. The document is checked in order, and parsing stops at the first over-long string or key. That violation is the first structured error. An object key is checked as soon as it has been read: before duplicate-key detection (`rejectDupKeys`), before the `:` separator is checked, and before the member's value is read. So `{"longkey":"longvalue"}` reports the key when both limits are exceeded, while `{"a":"longvalue","longkey":1}` reports the value. A syntax error that comes before the first violation is reported exactly as before.

R10. A document in which every string value and key is within its limit parses exactly as it would without the limits: same return value, same root value and no errors.

R11. Limits apply separately to each `parse()` call. If one `CharReader` fails a parse because of a limit, a later parse of a conforming document with the same reader succeeds and leaves `getStructuredErrors()` empty.

R12. The limits affect only readers created by `CharReaderBuilder`. The deprecated `Json::Reader` behaves as before.

## Compatibility

With the default settings (both limits `0`), parsing gives byte-for-byte the same results, return values and errors as before. The only visible change to a default-constructed builder is that `settings_` now also contains `"maxStringLength": 0` and `"maxKeyLength": 0`, and `validate()` still returns `true` for it.

## Examples

1. With `builder["maxStringLength"] = 3`, parsing `["abc","abcd"]` returns `false`. The first structured error has `offset_start == 7` and `offset_limit == 13`. `"abc"` has length 3, which equals the limit, so it is accepted.
2. Consider the 16-byte input `{"key":"é"}`, where the value is the 6-character escape sequence (backslash, `u`, `00e9`) inside quotes. With `builder["maxStringLength"] = 2` it parses successfully: the value decodes to 2 bytes, and the 3-byte key is not checked against `maxStringLength`. With `builder["maxStringLength"] = 1` the same input fails with the first error at offsets `7`..`15`, which is the quoted escape sequence in the source.
3. With `builder["maxKeyLength"] = 4`, parsing `{"name":"a very long value","address":1}` returns `false`. `"name"` has length 4 and is accepted, and the value is not limited. The first error covers `"address"`: `offset_start == 28`, `offset_limit == 37`. With `allowNumericKeys = true` and `maxKeyLength = 4`, `{12345:1}` fails with the first error at offsets `1`..`6`.
4. With `builder["maxKeyLength"] = -1`, `validate(&inv)` returns `false` and `inv` is `{"maxKeyLength": -1}`, and `newCharReader()` throws `Json::RuntimeError`. With `builder["maxStringLength"] = 2.5` the same happens for `"maxStringLength"`. With `builder["maxStringLength"] = 5.0` the setting is valid and means 5.
