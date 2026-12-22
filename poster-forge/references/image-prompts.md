# Image prompts

Recipes for `scripts/generate.ps1`; write prompts in English and fill the `<...>` parts from the brief

## Principles that keep images from being bland

Reference work is powerful because of camera and lighting setup, not the words high quality. Always specify these

- **Framing:** close crop, to chest or waist; never generate a still full-body standing pose
- **Something thrust at the camera:** hand or held item very large in front, face sharp behind; use strong foreshortening with a wide lens
- **Light:** strong rim light in the theme color from behind, soft key light on the face, deep black shadows
- **Skin and hair:** semi-realistic game render, visible skin pores, fine hair strands, to avoid the flat face of generic AI images

## Reference images

- `-Ref` order is image 1, image 2 as referenced in the prompt
- 1-3 angles of the job owner's character as the first images
- No more than 1 mood image, and state it is for light and mood only
- Never feed one image combining several posters; the style averages into blandness

## Required prompt ending

Close every character and prop image with this so the background can be cut:

```text
Isolated on a perfectly flat solid #00FF00 background with no gradient and no floor shadow.
No green light on the subject. Keep the whole silhouette inside the frame except where cropped.
No text, no logo, no UI, no watermark.
```

`toxic` theme or green items: do not use green rim light when generating; order white rim light and add color with `rim` and `grade` in the spec. `-Chroma` reduces green across the whole image; if the subject really has green, switch to another flat background color and plain `cutout.ps1`

## Recipes

Fill `<prompt ending>` with the block above

### 1. Hand or weapon thrust at camera (Support, Gang)

`-Aspect 1:1 -Ref <character>,<mood image>`

```text
Use image 1 for the character's identity: same face, hair and outfit.
Use image 2 for lighting and mood only. Do not copy its character or layout.

Promotional key art for an online roleplay game. Close-up three-quarter view.
<character> leans toward the camera, thrusting <hand or held item> forward in strong
foreshortening: it is huge in the foreground, the face sharp behind it.
Cropped at the chest. Low camera angle, 35mm wide lens.

Semi-realistic game render, visible skin pores, fine hair strands.
Hard saturated <theme color> rim light from behind, soft white key light on the face, deep crushed blacks.

<prompt ending>
```

### 2. Big calm face (square Welfare)

`-Aspect 1:1 -Ref <character>`

```text
Use image 1 for the character's identity: same face, hair and outfit.

Extreme close portrait of <character>, head tilted slightly down, looking past the camera,
<accessory, e.g. dark sunglasses>. Cropped at the shoulders, the head fills most of the frame.
85mm lens. Semi-realistic game render, visible skin pores, fine hair strands.
Strong <theme color> rim light on one side of the face and hair, the other side falling into shadow,
small lens flare at the edge of the jaw.

<prompt ending>
```

### 3. Couple or group (no more than 3 people)

`-Aspect 4:5 -Ref <person 1>,<person 2>`

```text
Use image 1 and image 2 for the identities of the two characters. Keep each face and outfit.

Dynamic promotional group shot for an online roleplay game. <person 1> in the foreground,
large, reaching toward the camera. <person 2> behind and higher, in a mid-air or seated pose.
Clear separation between the figures, no overlapping faces. Wide lens, low angle.
Semi-realistic game render. <theme color> rim light on both figures, deep shadows.

<prompt ending>
```

### 5. Vehicle or prop

`-Aspect 16:9 -Ref <vehicle or item image>`

```text
Use image 1 as the exact design of the object. Do not change its shape.

<object>, dramatic low front three-quarter view, wide lens, glossy reflections,
hard <theme color> rim light outlining the silhouette, dark underside.

<prompt ending>
```

### 6. Background

`-Aspect 16:9` or `1:1`, put in the spec at `background.image`, no background cut needed

```text
Atmospheric background plate for a game poster, no people and no vehicles.
<place, e.g. night city street, orchard, school hallway>. Strong depth of field blur,
<theme color> palette, one bright light source at <position>, darker on the side reserved for text.
No text, no logo, no UI, no watermark.
```

## Continue editing the same image

Pass the nearly right image as the first `-Ref` and write only what changes:

```text
Keep the character, pose, framing and background exactly the same.
Only change: <what to fix, e.g. make the rim light stronger / fix the hand so it has five natural fingers>.
```

