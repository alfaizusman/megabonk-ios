Shader "MegabonkIOS/SkinPreviewV2"
{
    Properties
    {
        _MainTex ("Skin texture", 2D) = "white" {}
        _Color ("Tint", Color) = (1,1,1,1)
        _AlphaClipping ("Alpha clipping", Float) = 0
        _Cutoff ("Alpha cutoff", Range(0,1)) = 0.5
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" "Queue"="Geometry" }
        Cull Back
        ZWrite On
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.0
            #include "UnityCG.cginc"
            sampler2D _MainTex;
            float4 _MainTex_ST;
            half4 _Color;
            half _AlphaClipping;
            half _Cutoff;
            struct appdata
            {
                float4 vertex : POSITION;
                float3 normal : NORMAL;
                float2 uv : TEXCOORD0;
            };
            struct v2f
            {
                float4 pos : SV_POSITION;
                float2 uv : TEXCOORD0;
                half3 normal : TEXCOORD1;
            };
            v2f vert(appdata v)
            {
                v2f o;
                o.pos = UnityObjectToClipPos(v.vertex);
                o.uv = TRANSFORM_TEX(v.uv, _MainTex);
                o.normal = UnityObjectToWorldNormal(v.normal);
                return o;
            }
            half4 frag(v2f i) : SV_Target
            {
                half4 c = tex2D(_MainTex, i.uv) * _Color;
                if (_AlphaClipping > 0.5) clip(c.a - _Cutoff);
                // Fixed, bounded soft toon lighting, unaffected by the
                // game's HDR light intensities or specular reflections.
                half n = saturate(dot(normalize(i.normal), normalize(half3(0.35, 0.8, 0.45))));
                half shade = n > 0.55 ? 1.0 : (n > 0.15 ? 0.87 : 0.72);
                return half4(saturate(c.rgb) * shade, 1.0);
            }
            ENDCG
        }
    }
    FallBack Off
}
