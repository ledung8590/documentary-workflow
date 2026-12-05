# Paper mode vocabulary (shots.json)

Exact values accepted by `scenes/paper/shot.js`. Anything else stops the run with
`shot <id>: unknown <what> "<value>" (known: ...)`. Check without drawing:
`node scripts/paperstills.mjs <project> --check`. Machine-readable list: `--vocab`.

## File shape
```json
{"film": {"cast": {"A": {"preset":"xoi","age":55}, "B": {"preset":"worker","age":50}},
          "sets": ["alley","factory"], "accent": "indigo", "frame": "kraft"},
 "shots": [ ... ]}
```
- `accent`: indigo | terracotta | moss | ochre | blue
- `frame`: kraft | wood | indigo | moss | terracotta | cream
- Cast presets: `xoi` (woman street seller), `worker` (factory woman), `workerM` (factory man), `retiree` (older man),
  `son`, `daughter` (about 35), `clerk` (office staff), `shadow` (unseen caller: dark silhouette, no face, headset).
  `age` changes hair and posture. `retiree` below 40 is drawn young: dark hair, no cap, blue work shirt.
- `look` (on a cast member, or on one `who[]` entry for that shot only):
  `{"young": true}` flashback version of any preset (no grey, upright; `retiree`, `xoi`, `worker` also change clothes/hair);
  `{"shadow": true}` any preset as a faceless dark silhouette; `{"headset": true}` adds a headset (`false` removes it from `shadow`).
  Example: `"S": {"preset":"shadow"}`, `"T": {"preset":"son","look":{"shadow":true}}`, `{"p":"D","look":{"young":true}}`.

## Shot fields
`id`, `at`, `layout`, `set`, `who[]`, `props[]`, `words[]`, `dev`, `cam`, `q`, `labels`.
- `q`: number shown on the question marker (top left). `labels`: two texts, split only.
- `cam`: push | push_left | push_right | pan_left | pan_right | pull
- `punch`: anchor (`S004 "330"`): a quick push-in on that word, with a soft paper slap. The striking word of a sentence: a number, a deadline, a loss.
- `who[].then`: `{"emo": "surprised", "at": "S001 \"120\""}` the person's expression changes on that word (animated shots only; the still keeps `emo`).

## The opening (first 30 s, `paper.py` checks it)
Every shot that starts in the first 30 s is rendered as an animated clip: people rise onto the stage, table things drop in one after
another, words pop in, the camera pushes harder. Write it like a trailer, not like the rest of the film:
- a shot every 2.5-4.5 s (`paper-hook-slow` over 4.5 s); the first shot a person's face (`paper-hook-open`), never a board or table;
- at least 2 beats (`punch` or `dev`) in the 30 s (`paper-hook-flat`), on the most surprising words;
- give the people `then` so their face reacts on the word; change layout almost every shot.

## Easy for a 55+ viewer (`paper.py` checks it)
The audience is older people (user 2026-12-04, "người già minh họa vậy có dễ hiểu chưa"). A picture must say the point without reading:
- a person in at least 70% of shots (`paper-people`), the one the sentence is about, reacting to the figure;
- at most 15% of shots with nobody and no device (`paper-still-life`): papers, booklets or a phone alone on a table say little; put them in a person's hands;
- a sheet's title is at most 4 syllables and has no number (`paper-sheet-text`); a figure goes in `words[]` with `on`, large;
- every comparison of two or more amounts is `tiers` side by side, every calculation a `sum`; at least one per 4 minutes (`paper-compare`);
- subtitles are drawn at size 56 for paper films.

## Layouts
| layout | set | people | notes |
|---|---|---|---|
| `stage` | one set, required | 1-3 | full figures on the floor |
| `close` | optional (none = plain panel) | 1-2 | large heads; keep to 1 person when `dev` is used |
| `table` | `"table"` or omitted | 0 | objects seen from above, `props` in a row |
| `split` | `["factory","alley"]` (one name = same set twice) | 2 (left, right) | divider in the middle |
| `board` | none | 0-1 | plain paper board, words and one device |

## Sets and people of the film (`projects/<id>/paper/film.js`, `paper.py` checks it)
Every film draws its own places and makes its own people; the kit sets and people below are examples to read, never used in a film
(`paper-own-set`, `paper-own-cast`), and a film.js that repeats another film's is a copy (`paper-own-copy`). Imagine them from the
script: who is this about, where do they live, what does their place look like (a thatched hut with woven bamboo walls for a poor
household, a rusty tin roof for a near-poor one, …). Both stills and animated clips load the file after the kit.
```js
(function () {
  const { PAL, piece, rect, rrect, ell, smooth, strip, shade, lerp, rnd, at, text, layer, DEG } = P, pr = P.props, { blob, win, door, tiles, areca, banana, hen } = P.draw;
  // a place: slots are where people stand (x = hips) or sit (seat 'low' = top 86 above the floor at y 925, 'chair')
  P.filmSet('hutYard', { slots: { step: { x: 520, seat: 'low', facing: 1 }, yard: { x: 1150 }, left: { x: 300 }, right: { x: 1400 } } },
    (c, t, cam, actors, o) => {
      layer(c, cam, 0, () => { /* sky */ });  layer(c, cam, 0.22, () => { /* far */ });  layer(c, cam, 0.58, () => { /* house */ });
      layer(c, cam, 0.78, () => { /* ground, things in the yard */ if (actors) actors(c); });  layer(c, cam, 1, () => { /* foreground */ });
    });
  // a person: P.person options (puppet.js): gender, skin, hair, grey, stoop, wrinkles, hairStyle bun|bob|pony|short, hat non|nonBack|scarf|cap,
  // top blouse|uniform|shirt|cardigan, topColor, innerColor, sleeve, bottomColor, wide, apron, badge, shoe, build; let age change them
  P.filmPerson('baNam', (age, look) => ({ gender: 'f', grey: 0.8, stoop: 0.4, wrinkles: 0.9, hairStyle: 'bun', hat: 'scarf', top: 'blouse', topColor: '#7E6A8A' }));
})();
```
Then `"film": {"cast": {"A": {"preset": "baNam", "age": 68}}, "sets": ["hutYard", "table"]}` and `"set": "hutYard"` in the shots.
Draw with the kit's paper pieces (`piece`, `layer` depth 0 / 0.22 / 0.4 / 0.58 / 0.78 / 1), as `scenes/paper/props.js` does; render a
few stills (`node scripts/paperstills.mjs <id> --only P001,P002`) and look at them before writing the rest.

## Sets and slots of the kit (examples only, `who[].slot`)
- `alley`: stool, stall, left, center, right
- `factory`: gate, left, center, right
- `office`: counter, counter2, clerk, clerk2 (behind the glass), bench, bench2, left, center, right
- `home`: chair, chair2, altar, left, center, right
- `hospital`: bench, bench2, left, center, right
- `rural` (house in the countryside, repair corner "SỬA XE" on the right): veranda, veranda2 (sit on the veranda step), yard,
  shop (at the motorbike being repaired), arrive, left, center, right
- `officeFront` (street front of the "BẢO HIỂM XÃ HỘI" building): steps, door (in the doorway), arrive, parking, left, center, right
- `board` layout: slot `left` or `right`. No slot = chosen from the pose (sitting poses take a seat).

## who[]
`{"p":"A","slot":"stool","pose":"sitLow","emo":"worried","hold":"booklet","facing":1,"age":70}`
- `pose`: stand, walk, sit, sitLow, hold, give, think, armsBack, read, point, open, slump,
  lookUp, count, sitThink, sitRead, sitTired, sitCount, sitPoint, call, sitCall, ride
  - `call` / `sitCall`: a phone at the ear (drawn even without `hold`). `{"p":"D","pose":"sitCall","emo":"worried"}`
  - `ride`: on a motorbike with a helmet, side view; takes the set's `arrive` slot when no slot is given, `hold` is ignored.
    `{"p":"D","pose":"ride"}` (set `officeFront` or `rural`; other sets: give a standing slot)
- `emo`: calm, worried, glad, tired, surprised
- `hold`: booklet | envelope[:label] | notes | paper | ticket[:number] | cane | phone | phone:ring (ringing arcs, lit screen)
- `facing`: 1 right, -1 left (default: toward the other person). `age` overrides the cast age.

## props[]
Stage and split, on the floor: `kind[@slot|@x]` with kind = stool, chair, bench, table, plant,
bicycle, motorbike, basket, repairBike (motorbike on a stand), toolbox, tyre. Example: `"bicycle@left"`, `"plant@1500"`,
`"repairBike@right"`.

Table layout, in a row, written `kind:arg1|arg2`:
- `lawSheet:2024` or `lawSheet:2024|Bảo hiểm|xã hội` (new law sheet with year stamp)
- `law:2014|old` (closed law booklet; `old` = faded)
- `calendar` (no numbers) or `calendar:1|THÁNG 7|năm 2025` (big, top, sub)
- `envelope:LƯƠNG HƯU`, `booklet`, `notes:3`, `paper:Title`, `ticket:046`
- `phone` (screen off), `phone:ring`, and three readable screens (also on a `board`; text comes from the narration):
  `phone:sms|Chúc mừng bác được nhận hỗ trợ|Số lạ` (message, sender), `phone:call|Số lạ|đang gọi` (caller, small line; it rings),
  `phone:link|Bấm vào đây để nhận tiền|nhan-tien.vn` (message, link text; a finger taps the link bar)
- small extras that do not take a cell: `teacup`, `pencil`, `hand:2` (hand on item 2)

## words[] (at most 4 per shot, 34 characters each)
`{"tag":"hạng hai?","style":"tag","by":"A","at":"S001 \"hạng hai\"","strike":"S002"}`
- `style`: `tag` (thought tag, default) | `plaque` | `label` | `slip` | `head` (largest)
- `by`: cast key; the tag is placed beside that person's head, never over a face
- `pos`: left | right | center | top | bottom | [x, y]. Omit to let the layout choose.
- `on`: table layout only, number of the item the word sits under (1 = first): it is placed below the item, clear of its title
- `pos` left / right / top / bottom is kept unless a face is there; without `pos` a word keeps off faces and set signs
- `strike`: anchor where the red strip crosses the word (in a still it is drawn struck)
- `size`: font size in px if the default is wrong

## dev (one per shot)
Common: `kind`, `at` (anchor where it starts), `dur` (seconds), `react` (emotion the people
change to), `title`, `sub`.
- `flip`: `{"kind":"flip","title":"Đóng tối thiểu","from":"20 năm","value":"15 năm"}`.
  No `from` = a covered "?" card that opens. `note` = small line (for example "ví dụ minh họa").
  The big part is the first number: `"value":"tối đa 6 tháng"` shows a big 6 with "tối đa" above and "tháng" below; a value
  with no number (`"không giới hạn"`) is shown whole at a medium size.
- `cover`: `{"kind":"cover","title":"Chênh mỗi tháng"}` covered "?" card that stays closed.
- `gauge`: `{"kind":"gauge","value":0.75,"label":"75%"}`; split: `"value":[0.75,0.45]`.
- `years`: `{"kind":"years","span":15,"sub":"cùng số năm"}` number-free calendar, pages fly off.
  `"from":2025,"to":2040` shows the years.
- `tabs`: `{"kind":"tabs","n":4,"lit":1}` numbered tabs, `lit` = the one highlighted.

Large figures, layout `board` or `table` only (best alone: at most one head word, no other props). Every text and number comes
from the narration:
- `tiers`: `{"kind":"tiers","title":"Mức hỗ trợ","rows":[["Hộ nghèo","50%"],["Hộ cận nghèo","40%"],["Khác","20%"]],"lit":1}`
  2-5 bars. Bar length follows the first number of each value; mixed units: give it yourself `["label","1,5 triệu",0.6]`,
  or `"bars":false` for equal bars. `lit` = highlighted row.
- `sum`: `{"kind":"sum","terms":[["264 nghìn","đang đóng"],["66 nghìn","hết hỗ trợ"]],"op":"+","result":["330 nghìn","mỗi tháng"]}`
  2-3 terms (`"value"` or `["value","label"]`), `op`: + | - | x (one, or a list for three terms), then "=" and the result card.
- `pipes`: `{"kind":"pipes","from":[["Bắt buộc","14%"],["Tự nguyện","8%"]],"to":"Quỹ hưu trí và tử tuất"}` two sources
  (`"label"` or `["label","value"]`) running into one pot.

## Examples
```json
{"id":"P001","at":"S001","layout":"stage","set":"alley","who":[{"p":"A","slot":"stool","pose":"sitLow","emo":"worried","hold":"booklet"}],"words":[{"tag":"hạng hai?","by":"A"}],"cam":"push_left"}
{"id":"P002","at":"S001 \"còn muốn\"","layout":"close","set":"alley","who":[{"p":"A","pose":"sitRead","emo":"surprised","hold":"booklet"}],"words":[{"tag":"đủ 20 năm?","strike":"S002 \"không còn\""}]}
{"id":"P003","at":"S002","layout":"board","who":[{"p":"B","pose":"armsBack","emo":"calm"}],"words":[{"tag":"Không còn đúng"},{"tag":"với quy định hôm nay"}]}
{"id":"P004","at":"S003","layout":"table","props":["law:2014|old","lawSheet:2024","calendar:1|THÁNG 7|năm 2025","teacup","hand:2"],"cam":"pan_right"}
{"id":"P005","at":"S003 \"đã hạ\"","layout":"table","props":["booklet","lawSheet:2024"],"dev":{"kind":"flip","title":"Đóng tối thiểu","from":"20 năm","value":"15 năm","at":"S003 \"mười lăm\""}}
{"id":"P006","at":"S004","layout":"split","set":["factory","alley"],"labels":["Đóng bắt buộc","Đóng tự nguyện"],"who":[{"p":"B","pose":"stand","emo":"glad"},{"p":"A","pose":"hold","emo":"glad","hold":"booklet"}],"dev":{"kind":"gauge","value":0.75,"label":"75%"}}
{"id":"P007","at":"S004 \"cùng mức\"","layout":"stage","set":"office","who":[{"p":"A","slot":"counter","pose":"give","emo":"calm","hold":"booklet"},{"p":"C","slot":"clerk","pose":"open","emo":"glad"},{"p":"B","slot":"bench","pose":"sit","emo":"calm","hold":"ticket:046"}],"words":[{"tag":"Cùng một khung","style":"label"}]}
{"id":"P011","at":"S007","layout":"table","q":1,"props":["envelope:LƯƠNG HƯU","envelope:LƯƠNG HƯU","pencil"],"words":[{"tag":"bắt buộc","on":1},{"tag":"tự nguyện","on":2},{"tag":"công thức nào?","style":"slip"}]}
{"id":"P013","at":"S008","layout":"split","set":["factory","alley"],"q":2,"labels":["Đóng bắt buộc","Đóng tự nguyện"],"who":[{"p":"B","pose":"stand","emo":"calm"},{"p":"A","slot":"stall","pose":"hold","emo":"calm"}],"dev":{"kind":"years","span":15,"sub":"cùng số năm","react":"tired"}}
{"id":"P020","at":"S010","layout":"split","labels":["Ông","Đầu dây bên kia"],"who":[{"p":"D","pose":"sitCall","emo":"worried"},{"p":"S","pose":"open"}]}
{"id":"P021","at":"S011","layout":"table","props":["phone:sms|Chúc mừng bác được nhận hỗ trợ|Số lạ","phone:call|Số lạ"],"words":[{"tag":"tin nhắn","on":1},{"tag":"cuộc gọi","on":2}]}
{"id":"P022","at":"S012","layout":"stage","set":"rural","who":[{"p":"D","look":{"young":true},"slot":"shop","pose":"hold","hold":"paper"},{"p":"A","slot":"veranda2","pose":"sitPoint","emo":"glad"}],"words":[{"tag":"sửa xe máy, làm ruộng","pos":"left"}]}
{"id":"P023","at":"S013","layout":"stage","set":"officeFront","who":[{"p":"D","pose":"ride"},{"p":"C","slot":"door","pose":"open","emo":"glad"}]}
{"id":"P014","at":"S008 \"một người\"","layout":"stage","set":"hospital","who":[{"p":"D","slot":"bench","pose":"sitTired","emo":"tired","hold":"cane"},{"p":"E","slot":"center","pose":"read","emo":"worried","hold":"paper"}],"words":[{"tag":"khoản chênh?","by":"E"}],"cam":"pan_left"}
```

## Rules the drawer keeps, and what to avoid
- Feet and floor props stay above y 880; words never cover a face.
- Few words, large: prefer 1-2 per shot. Long text wraps to two lines.
- One device per shot. With a device, use at most 2 people (1 in `close`).
- A number must come from the narration; use `years` without `from`/`to` when no year is spoken.
