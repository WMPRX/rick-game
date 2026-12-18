# rick-game

Ricks Clips tarzında (büyük beyaz kafa, 2D yüz ifadeleri, fıçı gövde, mürekkep "noodle" kollar ve bacaklar, mürekkep kontur)
**mobil oyunlara hazır 3D karakterler** üreten Claude skili. Hedef motorlar **Godot 4** ve **Unity (URP)**.

![Örnek kadro](examples/cast.png)

Skil: [`.claude/skills/ricks-game-chars/`](.claude/skills/ricks-game-chars/SKILL.md). Bu depo Claude Code'da açıldığında
otomatik yüklenir. Claude'a "kırmızı şapkalı bir postacı karakteri yap" demen yeterli.

## Ne üretir?

Küçük bir JSON spec'ten (şapka, saç, renkler, kıyafet desenleri, gözlük, sakal...) tamamen kodla şunlar çıkar:

- Tek bir skinned mesh (yaklaşık 5–6,5 bin üçgen, kontur dahil), 20 kemik (humanoid adlandırma) ve 2 materyal (gövde + yüz)
- **2D yüz dokusu ile ifadeler**: `deadpan, blink, sus, smug, shock, happy, panic, talk`. Yüzler orijinal 2D kitin çizimlerinden
  geliyor; motor sadece UV karesini kaydırıyor (blend shape yok, mobilde ucuz)
- 9 animasyon: `Idle, Walk, Run, Jump, Wave, Point, Cheer, Hit, Talk` (yerinde, 30 fps)
- `.glb` (Godot / Unity glTFast), `.fbx` (Unity) ve bir manifest `.json` (döngü ayarları, animasyon sırasında yüz değişimleri)
- Önizleme sayfası: dönen görünümler, pozlar ve 3D kafa üzerinde tüm ifadeler

Motor tarafı (`engine/`):

- **Godot:** `rick_toon.gdshader` (2 tonlu toon gölge, kontur, yüz atlası) + `rick_character.gd` (`play`, `set_face`, `say`, otomatik göz kırpma)
- **Unity:** UPM paketi. `Ricks/Toon` URP shader, `RickCharacter` bileşeni, FBX içe aktarma ayarları ve
  *Assets › Ricks › Build Character Prefab* menüsü (materyaller, Animator Controller ve prefab'ı tek tıkla kurar)

## Hızlı başlangıç

```bash
pip install bpy pillow numpy        # ya da kurulu Blender 4.2+ kullan; ayrıca rsvg-convert gerekir (apt: librsvg2-bin)
S=.claude/skills/ricks-game-chars
python3 $S/scripts/make.py $S/specs/captain.json --out out
# -> out/captain/captain.glb, .fbx, .json, _preview.png ...
```

Hazır bir örnek [`examples/captain/`](examples/captain) klasöründe. Godot'a sürükleyip bırakabilir ya da Unity'ye aktarabilirsin.

## Test durumu

- Blender 5.3 (bpy): 8 örnek karakterin hepsi derleniyor ve `check.py` doğrulamasından geçiyor (üçgen, kemik, ağırlık, klip, yüz UV, kontur bayrağı).
- Godot 4.5.1: içe aktarma, 9 klip ve döngü ayarları, toon shader, yüz değiştirme ve kontur render ederek test edildi.
- Unity: C# betikleri Unity API taslaklarına karşı derleniyor, ancak **Unity editöründe henüz çalıştırılmadı**. İlk kullanımda konsolu kontrol et.
