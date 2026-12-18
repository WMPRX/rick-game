using System;
using System.Collections.Generic;
using UnityEngine;

namespace Ricks.GameChars
{
    /// <summary>
    /// Drives a Ricks character: plays clips (Animator states or legacy Animation clips named
    /// Idle, Walk, Run, Jump, Wave, Point, Cheer, Hit, Talk), swaps the 2D face atlas tile,
    /// blinks, flaps the mouth while talking and applies the face events from the manifest.
    /// Put it on the model root. Use the Ricks/Toon shader (the prefab builder sets it up).
    /// </summary>
    [DisallowMultipleComponent]
    public class RickCharacter : MonoBehaviour
    {
        [Tooltip("<name>.json written by build.py")]
        public TextAsset manifest;
        [Tooltip("Optional. Found in children when empty. A legacy Animation is used when there is no Animator.")]
        public Animator animator;
        [Tooltip("Replace imported (e.g. glTFast) materials with Ricks/Toon at start")]
        public bool applyToonMaterials = true;
        public string startClip = "Idle";
        public float crossFade = 0.15f;
        public bool autoBlink = true;
        public bool useFaceEvents = true;

        public string[] faces = { "deadpan", "blink", "sus", "smug", "shock", "happy", "panic", "talk" };
        /// <summary>The face the character holds; blinks and talking return to it.</summary>
        public string Face { get; private set; } = "deadpan";
        public string CurrentClip { get; private set; } = "";
        public event Action<string> FaceChanged;

        static readonly int FaceTileId = Shader.PropertyToID("_FaceTile");
        static readonly int FaceTilesId = Shader.PropertyToID("_FaceTiles");
        static readonly int IsFaceId = Shader.PropertyToID("_IsFace");
        static readonly int BaseMapId = Shader.PropertyToID("_BaseMap");

#pragma warning disable 0649 // filled by JsonUtility
        [Serializable] class FaceEvent { public int frame; public string face; }
        [Serializable] class Clip { public string name; public int frames; public bool loop; public bool talk; public FaceEvent[] face_events; }
        [Serializable] class Manifest { public string name; public int fps = 30; public string[] faces; public Clip[] clip_list; }

#pragma warning restore 0649

        readonly Dictionary<string, Clip> _clips = new Dictionary<string, Clip>();
        readonly List<Material> _faceMats = new List<Material>();
        Animation _legacy;
        float _fps = 30f;
        string _shown = "";
        float _blinkLeft, _nextBlink = 2f, _talkLeft, _talkClock, _clipStart;
        int _eventIdx = -1;

        void Awake()
        {
            if (manifest != null)
            {
                var m = JsonUtility.FromJson<Manifest>(manifest.text);
                if (m != null)
                {
                    if (m.faces != null && m.faces.Length > 0) faces = m.faces;
                    _fps = m.fps > 0 ? m.fps : 30;
                    if (m.clip_list != null) foreach (var c in m.clip_list) _clips[c.name] = c;
                }
            }
            if (animator == null) animator = GetComponentInChildren<Animator>();
            if (animator == null) _legacy = GetComponentInChildren<Animation>();
            SetupMaterials();
        }

        void Start()
        {
            if (_legacy != null)
                foreach (AnimationState s in _legacy)
                    if (_clips.TryGetValue(s.name, out var c)) s.wrapMode = c.loop ? WrapMode.Loop : WrapMode.ClampForever;
            if (!string.IsNullOrEmpty(startClip)) Play(startClip, 0f);
            Show(Face);
            _nextBlink = UnityEngine.Random.Range(1.5f, 4f);
        }

        /// <summary>Play a clip by name with a cross-fade (seconds, negative = default).</summary>
        public void Play(string clip, float fade = -1f)
        {
            if (fade < 0f) fade = crossFade;
            if (animator != null) animator.CrossFadeInFixedTime(clip, fade);
            else if (_legacy != null && _legacy[clip] != null) _legacy.CrossFade(clip, fade);
            else { Debug.LogWarning($"RickCharacter: cannot play {clip}", this); return; }
            CurrentClip = clip; _clipStart = Time.time; _eventIdx = -1;
            if (_clips.TryGetValue(clip, out var c) && c.talk) Say(c.frames / _fps);
        }

        /// <summary>Hold an expression (one of <see cref="faces"/>).</summary>
        public void SetFace(string face)
        {
            if (Array.IndexOf(faces, face) < 0) { Debug.LogWarning($"RickCharacter: unknown face {face}", this); return; }
            Face = face;
            if (_talkLeft <= 0f && _blinkLeft <= 0f) Show(face);
        }

        /// <summary>Flap the mouth for a line of dialogue.</summary>
        public void Say(float seconds) { _talkLeft = seconds; _talkClock = 0f; }

        public void Blink()
        {
            if (Face == "shock" || Face == "panic" || Face == "blink") return;
            _blinkLeft = 0.12f; Show("blink");
        }

        void Update()
        {
            if (useFaceEvents) RunFaceEvents();
            float dt = Time.deltaTime;
            if (_talkLeft > 0f)
            {
                _talkLeft -= dt; _talkClock += dt;
                Show(_talkLeft <= 0f ? Face : ((int)(_talkClock / 0.11f) % 2 == 0 ? "talk" : Face));
                return;
            }
            if (_blinkLeft > 0f)
            {
                _blinkLeft -= dt;
                if (_blinkLeft <= 0f) Show(Face);
            }
            else if (autoBlink)
            {
                _nextBlink -= dt;
                if (_nextBlink <= 0f) { _nextBlink = UnityEngine.Random.Range(2f, 5f); Blink(); }
            }
        }

        void RunFaceEvents()
        {
            if (string.IsNullOrEmpty(CurrentClip) || !_clips.TryGetValue(CurrentClip, out var c)) return;
            if (c.face_events == null || c.face_events.Length == 0) return;
            float len = Mathf.Max(c.frames / _fps, 1e-3f);
            float t = Time.time - _clipStart;
            if (animator != null)
            {
                var info = animator.GetCurrentAnimatorStateInfo(0);
                if (info.IsName(CurrentClip)) t = info.normalizedTime * info.length;
            }
            else if (_legacy != null && _legacy[CurrentClip] != null) t = _legacy[CurrentClip].time;
            if (c.loop) t %= len;
            float frame = t * _fps;
            int idx = -1;
            for (int i = 0; i < c.face_events.Length; i++) if (frame >= c.face_events[i].frame) idx = i;
            if (idx >= 0 && idx != _eventIdx) { _eventIdx = idx; SetFace(c.face_events[idx].face); }
        }

        void Show(string face)
        {
            if (face == _shown) return;
            _shown = face;
            int idx = Mathf.Max(0, Array.IndexOf(faces, face));
            foreach (var m in _faceMats) m.SetFloat(FaceTileId, idx);
            FaceChanged?.Invoke(face);
        }

        void SetupMaterials()
        {
            var toon = Shader.Find("Ricks/Toon");
            foreach (var r in GetComponentsInChildren<Renderer>(true))
            {
                var mats = r.materials;               // instances: every character keeps its own face
                bool changed = false;
                for (int i = 0; i < mats.Length; i++)
                {
                    var m = mats[i];
                    if (m == null) continue;
                    bool isFace = m.name.Contains("_face");
                    if (applyToonMaterials && toon != null && m.shader != toon)
                    {
                        var tex = FindTexture(m);
                        m = new Material(toon) { name = mats[i].name };
                        m.SetTexture(BaseMapId, tex);
                        mats[i] = m; changed = true;
                    }
                    if (m.HasProperty(IsFaceId))
                    {
                        if (isFace) m.SetFloat(IsFaceId, 1f);
                        if (m.GetFloat(IsFaceId) > 0.5f)
                        {
                            m.SetFloat(FaceTilesId, faces.Length);
                            _faceMats.Add(m);
                        }
                    }
                }
                if (changed) r.materials = mats;
            }
            if (_faceMats.Count == 0) Debug.LogWarning("RickCharacter: no face material (name *_face or _IsFace = 1) found", this);
        }

        static Texture FindTexture(Material m)
        {
            foreach (var p in new[] { "_BaseMap", "baseColorTexture", "_MainTex", "_BaseColorMap" })
                if (m.HasProperty(p) && m.GetTexture(p) != null) return m.GetTexture(p);
            return m.mainTexture;
        }
    }
}
