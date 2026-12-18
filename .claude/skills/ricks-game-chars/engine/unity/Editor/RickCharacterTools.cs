using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;

namespace Ricks.GameChars.EditorTools
{
#pragma warning disable 0649 // filled by JsonUtility
    [Serializable] class ClipInfo { public string name; public bool loop; }
    [Serializable] class ManifestInfo { public string name; public string[] faces; public ClipInfo[] clip_list; }

#pragma warning restore 0649

    static class RickManifest
    {
        /// <summary>The build.py manifest that sits next to a model (captain.fbx -> captain.json), or null.</summary>
        public static ManifestInfo For(string modelPath)
        {
            var p = Path.ChangeExtension(modelPath, ".json");
            if (!File.Exists(p)) return null;
            var m = JsonUtility.FromJson<ManifestInfo>(File.ReadAllText(p));
            return m != null && m.clip_list != null && m.clip_list.Length > 0 ? m : null;
        }

        public static string ClipName(string take)
        {
            int bar = take.LastIndexOf('|');            // Blender FBX takes are "<armature>|<action>"
            return bar >= 0 ? take.Substring(bar + 1) : take;
        }
    }

    /// <summary>Import settings for any FBX that has a Ricks manifest beside it.</summary>
    class RickModelPostprocessor : AssetPostprocessor
    {
        void OnPreprocessModel()
        {
            if (!assetPath.EndsWith(".fbx", StringComparison.OrdinalIgnoreCase)) return;
            if (RickManifest.For(assetPath) == null) return;
            var mi = (ModelImporter)assetImporter;
            mi.bakeAxisConversion = true;               // Blender -Y forward / Z up -> Unity +Z / Y up, no root rotation
            mi.importCameras = false;
            mi.importLights = false;
            mi.importBlendShapes = false;
            mi.skinWeights = ModelImporterSkinWeights.Standard;   // 4 bones per vertex (the mesh uses at most 2)
            if (mi.importSettingsMissing) mi.animationType = ModelImporterAnimationType.Generic;
        }

        void OnPreprocessAnimation()
        {
            var m = RickManifest.For(assetPath);
            var mi = assetImporter as ModelImporter;
            if (m == null || mi == null || mi.clipAnimations.Length > 0) return;   // keep the user's own clip edits
            var clips = mi.defaultClipAnimations;
            foreach (var c in clips)
            {
                c.name = RickManifest.ClipName(c.name);
                var info = m.clip_list.FirstOrDefault(x => x.name == c.name);
                c.loopTime = info != null && info.loop;
            }
            mi.clipAnimations = clips;
        }
    }

    /// <summary>Assets > Ricks > Build Character Prefab: toon materials + Animator Controller + RickCharacter.</summary>
    static class RickPrefabBuilder
    {
        const string Menu = "Assets/Ricks/Build Character Prefab";

        [MenuItem(Menu, true)]
        static bool Validate()
        {
            var path = AssetDatabase.GetAssetPath(Selection.activeObject);
            return Selection.activeObject is GameObject && RickManifest.For(path) != null;
        }

        [MenuItem(Menu)]
        static void Build()
        {
            var modelPath = AssetDatabase.GetAssetPath(Selection.activeObject);
            var m = RickManifest.For(modelPath);
            var dir = Path.GetDirectoryName(modelPath).Replace('\\', '/');
            var name = string.IsNullOrEmpty(m.name) ? Path.GetFileNameWithoutExtension(modelPath) : m.name;
            var shader = Shader.Find("Ricks/Toon");
            if (shader == null) { Debug.LogError("Ricks/Toon shader not found (is URP installed?)"); return; }

            // materials
            var subAssets = AssetDatabase.LoadAllAssetsAtPath(modelPath);
            Func<string, Texture> FindTex = suffix =>
                AssetDatabase.LoadAssetAtPath<Texture2D>($"{dir}/{name}_{suffix}.png")
                ?? subAssets.OfType<Texture2D>().FirstOrDefault(t => t.name.EndsWith("_" + suffix));
            var body = MakeMat(shader, $"{dir}/{name}_body_toon.mat", FindTex("body"), false);
            var face = MakeMat(shader, $"{dir}/{name}_face_toon.mat", FindTex("face"), true);
            face.SetFloat("_FaceTiles", m.faces != null && m.faces.Length > 0 ? m.faces.Length : 8);

            // animator controller with one state per clip
            var ctrlPath = $"{dir}/{name}.controller";
            var ctrl = AssetDatabase.LoadAssetAtPath<AnimatorController>(ctrlPath) ?? AnimatorController.CreateAnimatorControllerAtPath(ctrlPath);
            var sm = ctrl.layers[0].stateMachine;
            var clips = subAssets.OfType<AnimationClip>().Where(c => !c.name.StartsWith("__preview__")).ToArray();
            foreach (var clip in clips)
            {
                var stateName = RickManifest.ClipName(clip.name);
                var st = sm.states.Select(s => s.state).FirstOrDefault(s => s.name == stateName) ?? sm.AddState(stateName);
                st.motion = clip;
                if (stateName == "Idle") sm.defaultState = st;
            }

            // prefab
            var model = AssetDatabase.LoadAssetAtPath<GameObject>(modelPath);
            var go = (GameObject)PrefabUtility.InstantiatePrefab(model);
            foreach (var r in go.GetComponentsInChildren<Renderer>(true))
            {
                var mats = r.sharedMaterials;
                for (int i = 0; i < mats.Length; i++)
                    mats[i] = mats[i] != null && mats[i].name.Contains("_face") ? face : body;
                r.sharedMaterials = mats;
            }
            var anim = go.GetComponentInChildren<Animator>() ?? go.AddComponent<Animator>();
            anim.runtimeAnimatorController = ctrl;
            anim.applyRootMotion = false;
            var rc = go.GetComponent<RickCharacter>() ?? go.AddComponent<RickCharacter>();
            rc.manifest = AssetDatabase.LoadAssetAtPath<TextAsset>(Path.ChangeExtension(modelPath, ".json"));
            rc.animator = anim;
            rc.applyToonMaterials = false;
            var prefabPath = $"{dir}/{name}.prefab";
            PrefabUtility.SaveAsPrefabAsset(go, prefabPath);
            UnityEngine.Object.DestroyImmediate(go);
            AssetDatabase.SaveAssets();
            Selection.activeObject = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPath);
            Debug.Log($"Ricks: built {prefabPath} ({clips.Length} clips)");
        }

        static Material MakeMat(Shader shader, string path, Texture tex, bool isFace)
        {
            var mat = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (mat == null) { mat = new Material(shader); AssetDatabase.CreateAsset(mat, path); }
            mat.shader = shader;
            mat.SetTexture("_BaseMap", tex);
            mat.SetFloat("_IsFace", isFace ? 1f : 0f);
            if (isFace) mat.EnableKeyword("_ISFACE_ON"); else mat.DisableKeyword("_ISFACE_ON");
            EditorUtility.SetDirty(mat);
            return mat;
        }
    }
}
