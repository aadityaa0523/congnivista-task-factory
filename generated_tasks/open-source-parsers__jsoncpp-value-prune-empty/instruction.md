# Recursive pruning of nulls and empty containers

## Background
`Json::Value` can remove a single object member (`removeMember`) or array element (`removeIndex`). It has no way to clean up a whole document by dropping `null`s, empty strings and empty arrays or objects at every depth. This is a common step before writing a document to storage or sending it over the wire. Add a recursive, bottom-up pruning operation. You choose which categories it removes, and it reports how many entries it removed.

## Public interface
In `include/json/value.h`, namespace `Json`, add a new enum at namespace scope (next to the other enums such as `PrecisionType`):

```cpp
enum PruneOption {
  pruneNulls = 1,
  pruneEmptyArrays = 2,
  pruneEmptyObjects = 4,
  pruneEmptyStrings = 8
};
```

Add a new public, non-const member function to `class Json::Value`:

```cpp
ArrayIndex prune(unsigned options);
```

`options` is a bitwise OR of `PruneOption` values. For example, `v.prune(Json::pruneNulls | Json::pruneEmptyObjects)`. The function returns the number of object members and array elements removed.

## Required behaviour
R1. If `options == 0`, `prune` changes nothing and returns 0. Bits other than the four `PruneOption` flags are ignored. If no recognised flag is set, nothing is removed and 0 is returned.

R2. A value is removable only if its category is selected:
- `nullValue`: needs `pruneNulls`.
- An `arrayValue` with `size() == 0`: needs `pruneEmptyArrays`.
- An `objectValue` with `size() == 0`: needs `pruneEmptyObjects`.
- A `stringValue` of length 0: needs `pruneEmptyStrings`.

Nothing else is ever removed. This includes `" "` and other non-empty strings, `false`, `0`, `0u` and `0.0`.

R3. Only object members and array elements are candidates for removal. Pruning applies at every nesting depth, inside every container that is kept.

R4. Processing is post-order. Each member or element's own subtree is pruned first, and only then is the member or element tested against R2. So a container that becomes empty through pruning is itself removed when its category is selected. Example: `{"a":{"b":null}}` with `pruneNulls | pruneEmptyObjects` becomes `{}`, and the call returns 2.

R5. A container that becomes empty is kept if its category is not selected. Example: `{"a":{"b":null}}` with `pruneNulls` alone becomes `{"a":{}}`, and the call returns 1.

R6. Containers that were already empty before the call are removed when their flag is set. Example: `{"x":[],"y":{}}` with `pruneEmptyArrays` becomes `{"y":{}}` and returns 1.

R7. Arrays are compacted:
- Kept elements stay in their original relative order.
- Kept elements are renumbered with consecutive indices starting at 0.
- `size()` afterwards equals the number of kept elements.

Example: `[1,null,2,[],3]` with `pruneNulls | pruneEmptyArrays` becomes `[1,2,3]` (size 3) and returns 2.

R8. In objects, kept members keep their names and values. Removed members are no longer reported by `isMember`, `getMemberNames` or `size()`.

R9. The value `prune` is called on is never removed, and its `type()` never changes.
- On `null`, `{}` or `[]` the call returns 0 and leaves the value unchanged.
- An object or array that ends up with no members stays an empty object or empty array of the same type.

R10. Calling `prune` on a scalar returns 0 and has no effect. Scalars are null, bool, int, uint, real and string, including an empty string.

R11. The return value is the total number of members and elements removed, at all depths. Each removal counts exactly 1. Removals inside a subtree are counted even if that subtree's container is later removed itself. Example: `[{}, {"a":null}]` with `pruneNulls | pruneEmptyObjects` becomes `[]` and returns 3.

R12. Kept values are otherwise unchanged at every depth. They keep their payload, comments (`getComment`/`hasComment`) and source offsets (`getOffsetStart`/`getOffsetLimit`), including array elements whose index changed because of compaction. The comments and offsets of the value `prune` is called on are also unchanged.

## Compatibility
This is a new, opt-in API. Nothing else changes: parsing, writing, comparison and every existing `Value` member function behave exactly as before.

## Examples
Using all four flags (`options = 15`):

```
input : {"a":{"b":null},"c":[1,null,2,[],3],"d":"","e":0,"f":" ","g":false}
result: {"c":[1,2,3],"e":0,"f":" ","g":false}      returns 5
```

Using `pruneNulls` only:

```
input : {"a":{"b":null},"c":[null,[]],"d":""}
result: {"a":{},"c":[[]],"d":""}                    returns 2
```

Using `pruneEmptyStrings | pruneEmptyArrays`:

```
input : [["", ""], "x", []]
result: ["x"]                                       returns 4
```

Root is never removed (`pruneNulls | pruneEmptyObjects`):

```
input : {"a":null}
result: {}                                          returns 1
```
