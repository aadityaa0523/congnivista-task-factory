# Collapse containers below a nesting depth onto one line

## Background

`Json::StreamWriterBuilder` can produce fully indented output, or fully compact output when `indentation` is `""`. It has no middle ground. Small leaf structures such as coordinate pairs, `{ "x" : 1, "y" : 2 }` records or short lists of tags are spread over many lines, which makes large documents hard to read. A new setting should write every array or object nested at or below a chosen depth on a single line, while shallower levels keep their normal layout.

## Public interface

There are no new classes or functions. The feature is one new settings key on `Json::StreamWriterBuilder` (header `include/json/writer.h`, namespace `Json`):

- **`"inlineDepth"`**: an integer.
  - `StreamWriterBuilder::setDefaults()` sets it to `-1`, which disables the feature.
  - Any negative integer also disables the feature. So does a `null` value, or the key missing from `settings_`.
  - A value `d >= 0` enables the feature at depth `d`.
  - `StreamWriterBuilder::validate()` accepts the key when its value is `null` or a value for which `Json::Value::isInt()` is true. That includes integral reals in `int` range, such as `2.0`, which means `2`. Every other value makes the key invalid (see R2).

## Required behaviour

**R1.** `setDefaults()` stores `settings["inlineDepth"] = -1`. When `inlineDepth` is negative, `null` or absent, output is byte-for-byte identical to the existing writer, for every value and every combination of the other settings.

**R2.** Suppose `inlineDepth` is present, not `null`, and `isInt()` is false. Examples are strings like `"2"`, booleans, arrays, objects, non-integral reals like `1.5`, and integers outside the `int` range.
- `newStreamWriter()` throws an exception derived from `Json::Exception` (a `Json::RuntimeError`). `Json::writeString` with that builder therefore throws too.
- `validate(nullptr)` returns `false`.
- `validate(&invalid)` returns `false` and sets `invalid["inlineDepth"]` to the offending value.

With a valid `inlineDepth` and only known keys, `validate()` returns `true`. Reporting of unknown keys is unchanged.

**R3.** When `"indentation"` is the empty string, `inlineDepth` has no effect. Output is byte-identical to the feature being disabled, even for `d >= 0`.

**R4.** Depth works like this:
- The root value is at depth 0.
- Each member value of an object, and each element of an array, is one deeper than its container.

Let `d >= 0` and the indentation be non-empty. Every array or object at depth `>= d` is written *inline* unless R11 prevents it. Scalars are never affected, except that scalars inside an inline container are written as part of it.

**R5.** A non-empty inline array is written as `"[ "`, then its elements' inline text joined with `", "`, then `" ]"`. Elements appear in index order `0 .. size()-1`.

**R6.** A non-empty inline object is written as `"{ "`, then its members joined with `", "`, then `" }"`.
- Each member is the quoted key, then the colon symbol, then the inline text of the member value.
- Members appear in ascending byte order of their keys, which is the order the regular writer uses (`getMemberNames()` order).
- Keys are quoted and escaped exactly as the regular writer does it, including `emitUTF8`.
- The colon symbol is `" : "`, or `": "` when `enableYAMLCompatibility` is true.

**R7.** Empty arrays and objects are always written as `[]` and `{}`. Everything inside an inline container is inline, whatever its depth, size or text length. It contains no newlines, no indentation and no line-length wrapping.

**R8.** Scalars inside inline containers are written exactly as the regular writer writes them:
- integers and booleans as usual;
- strings with the usual escaping and `emitUTF8`;
- reals using `precision`, `precisionType` and `useSpecialFloats`;
- `null` as `null`, or as the empty string when `dropNullPlaceholders` is true. For example, `[null, 1]` becomes `[ , 1 ]`.

**R9.** An inline container is placed where a scalar would be:
- As an object member value, it follows the key and colon symbol directly, on the same line. There is no line break between the colon symbol and the opening bracket or brace.
- As an element of a multi-line array, it sits on its own line with the normal element indentation.
- When the root is inline, the whole output is exactly the inline text.

Separating commas are written as usual. No trailing newline is added; the writer never adds one.

**R10.** Containers that are not written inline keep the existing layout exactly:
- A non-inline container that is a member value starts on the next line after `"key" : `, including the trailing space, as today.
- With `commentStyle` `"All"`, every non-empty array is multi-line.
- With `commentStyle` `"None"`, an array with any non-empty array or object element is multi-line, even if that element is written inline. Other arrays follow the existing single-line and width rules.

**R11.** With `commentStyle` `"All"`, a container is not inlined if it, or any descendant at any depth, has a comment in any placement (`commentBefore`, `commentAfterOnSameLine` or `commentAfter`).
- Such a container uses the normal layout, and its comments are written as today.
- Each of its children is then checked on its own, at the child's depth.
- When the root has a comment in its subtree, `inlineDepth` 0 therefore does not put the whole document on one line.

**R12.** With `commentStyle` `"None"`, comments never prevent inlining. They are not written, as today.

**R13.** A `StreamWriter` from the builder can be used for several `write()` calls. Depth counting starts at 0 on every call, so the same input always produces the same output.

## Compatibility

`setDefaults()` stores `inlineDepth` as `-1`. With that value, or a negative, `null` or missing value, the output of `StreamWriterBuilder`, `writeString`, `operator<<` and `Value::toStyledString()` is unchanged byte-for-byte. The legacy writers (`FastWriter`, `StyledWriter`, `StyledStreamWriter`) are not affected.

## Examples

The outputs below are C++ string literals. The builder uses default settings (indentation `"\t"`, commentStyle `"All"`) unless stated otherwise.

Input `{"a":[1,2],"b":{"c":true,"d":null},"e":"x"}`:

- `inlineDepth = 1`:
  `"{\n\t\"a\" : [ 1, 2 ],\n\t\"b\" : { \"c\" : true, \"d\" : null },\n\t\"e\" : \"x\"\n}"`
- `inlineDepth = 0`:
  `"{ \"a\" : [ 1, 2 ], \"b\" : { \"c\" : true, \"d\" : null }, \"e\" : \"x\" }"`

Input `{"a":{"b":[1,[2]],"c":3}}` with `inlineDepth = 2`:
`"{\n\t\"a\" : \n\t{\n\t\t\"b\" : [ 1, [ 2 ] ],\n\t\t\"c\" : 3\n\t}\n}"`

Input `[{"k":"v"},[]]` with `inlineDepth = 1` and `enableYAMLCompatibility = true`:
`"[\n\t{ \"k\": \"v\" },\n\t[]\n]"`

Input `{"x":{"y":1},"z":[3]}`, where `root["x"]` has the comment `"// c"` placed `commentAfterOnSameLine`, with `inlineDepth = 0`:
`"{\n\t\"x\" : \n\t{\n\t\t\"y\" : 1\n\t}, // c\n\t\"z\" : [ 3 ]\n}"`

The same input with `commentStyle = "None"`:
`"{ \"x\" : { \"y\" : 1 }, \"z\" : [ 3 ] }"`
