# Locate the deepest parsed value at a source offset

## Background

When a document is parsed with `CharReader` (or the legacy `Reader`), every `Json::Value` already records the `[start, limit)` byte range of its source text, available through `getOffsetStart()` and `getOffsetLimit()`. There is no way to go the other way: given a byte offset in the source text (for example an editor cursor), find the value that the offset belongs to. This task adds a lookup on `Json::Value` that returns the deepest value in a subtree whose recorded range contains a given offset.

## Public interface

Add two public member functions to `class Json::Value` in `include/json/value.h`:

```cpp
namespace Json {
class Value {
public:
  // ...
  Value const* findAtOffset(ptrdiff_t offset) const;
  Value* findAtOffset(ptrdiff_t offset);
};
} // namespace Json
```

No reader or writer settings are added or changed. The way offsets are recorded during parsing does not change.

## Required behaviour

Terminology: a value `v` is **positioned** iff `v.getOffsetStart() < v.getOffsetLimit()`. Otherwise (start == limit, or start > limit) it is **unpositioned**. A positioned value **contains** offset `o` iff `getOffsetStart() <= o < getOffsetLimit()`. The limit is exclusive. An unpositioned value contains no offset.

- **R1**: `findAtOffset(o)` can be called on a value of any type (null, int, uint, real, string, boolean, array, object). It never throws or asserts. It returns either `nullptr` or a pointer to `*this` or to a node stored somewhere inside `*this`'s subtree. It never returns a pointer to a temporary, a copy, or `Value::nullSingleton()`, unless that is the object the call was made on.
- **R2**: If `*this` is positioned and does not contain `o`, the result is `nullptr`. Its children (array elements and object member values) are not examined, even if their own recorded ranges would contain `o`.
- **R3**: If `*this` is positioned and contains `o`: when `*this` is an array or object and searching its children (R5) yields a non-null result, that result is returned. Otherwise `this` is returned. This includes empty containers and all scalar types.
- **R4**: If `*this` is unpositioned, it is never returned itself. When it is an array or object, the result is the first non-null result of searching its children (R5), or `nullptr` if there is none. An unpositioned scalar, for example a default-constructed `Value`, always yields `nullptr`.
- **R5**: Searching the children means applying `findAtOffset(o)` recursively to each child, so R2–R4 apply at every level. Children are visited in the same order as `begin()`/`end()` iteration: array elements by increasing index, object members in member-name order (the order of `getMemberNames()`). The first non-null child result wins, even if a later child would also match.
- **R6**: The result is therefore the deepest matching value. For a parsed document, if `o` lies inside a scalar's range, that scalar is returned. If it lies inside a container's range but not inside any element/member value range, the container is returned.
- **R7**: The non-const overload returns a non-const pointer to exactly the same node that the const overload returns for the same object and offset. Modifying the value through it modifies the tree.
- **R8**: For documents parsed with `CharReaderBuilder` (with default or other settings), the offsets are exactly those reported by `getOffsetStart()`/`getOffsetLimit()`. A string value's range runs from its opening quote through its closing quote, inclusive. A number's range covers the whole numeric token, including sign, fraction and exponent. `true`/`false`/`null` cover the literal. An object covers `{` through the matching `}`, and an array covers `[` through the matching `]`. Offsets are byte offsets from the beginning of the document passed to `parse()`. When a UTF-8 BOM is skipped (`skipBom`), they count from the first byte after the BOM.
- **R9**: As a consequence, for a parsed document:
  - An offset on an object key's text (including the key's quotes), the `:`, a `,`, whitespace, or a comment inside a container returns the innermost enclosing container.
  - An offset on the opening or closing quote of a string value returns that string value.
  - An offset on a container's own opening or closing bracket/brace returns that container.
  - A negative offset, an offset in whitespace before the root value, and any offset `>=` the root's `getOffsetLimit()` return `nullptr`.
- **R10**: Copy construction and copy assignment of `Value` preserve offsets. `findAtOffset` on a copy of a parsed tree finds the corresponding node inside the copy (not inside the original).
- **R11**: Because unpositioned containers are transparent (R4), a parsed subtree stored into a programmatically built container is still found. For example, `Value w(objectValue); w["doc"] = root;` followed by `w.findAtOffset(o)` returns the node under `w["doc"]` corresponding to what `root.findAtOffset(o)` would return. It returns `nullptr` where that would be `nullptr`.

## Compatibility

The change is purely additive. No existing function, setting, default, parse result, recorded offset or serialized output changes.

## Examples

Document (35 bytes, parsed with a default `CharReaderBuilder`):

```
{"a": [10, {"b": "xy"}], "c": true}
```

Byte positions: `{`=0, key `"a"`=1..3, `[`=6, `10`=7..8, `,`=9, inner `{`=11, key `"b"`=12..14, `"xy"`=17..20, inner `}`=21, `]`=22, `,`=23, `true`=30..33, final `}`=34.

| offset | result |
|---|---|
| 0, 2, 4, 23, 34 | `&root` |
| 7, 8 | `&root["a"][0]` (the `10`) |
| 6, 9, 22 | `&root["a"]` |
| 11, 13, 21 | `&root["a"][1]` |
| 17, 18, 20 | `&root["a"][1]["b"]` |
| 30, 33 | `&root["c"]` |
| -1, 35, 100 | `nullptr` |

Transparency: `Json::Value w(Json::objectValue); w["doc"] = root;` then `w.findAtOffset(18) == &w["doc"]["a"][1]["b"]`, `w.findAtOffset(0) == &w["doc"]`, `w.findAtOffset(35) == nullptr`.

Pruning: with `Json::Value arr; arr.append(1);`, `arr.setOffsetStart(0); arr.setOffsetLimit(3); arr[0].setOffsetStart(5); arr[0].setOffsetLimit(8);`, `arr.findAtOffset(6)` returns `nullptr` and `arr.findAtOffset(1)` returns `&arr`.
