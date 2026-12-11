# حوار 0.3.4 — بناء Android Release خاص وموقّع

هذه حزمة المشروع المصدرية وليست APK جاهزاً. لا تعني نسخة Release اعتماد التطبيق للإنتاج أو للتواصل الحساس. البناء معطل افتراضياً ويحتاج اختياراً صريحاً ومفتاح توقيع. استخدم مستودعاً خاصاً وأجهزة اختبار وبيانات اصطناعية فقط. لم يتم تنفيذ Gradle أو المحاكي أو Rust في بيئة إعداد هذه الحزمة.

## 1. رفع المشروع

فك ضغط الأرشيف. مجلد `HIWAR` يحتوي `android` و`backend` و`.github` وباقي المصدر. انسخ محتوياته، بما فيها الملفات المخفية، إلى نسخة محلية من مستودعك الحالي. لا تحذف مجلد `.git` الموجود في نسختك المحلية ولا تستخدم force push. الأرشيف الجديد يستثني تاريخ Git وملفات التخزين المؤقت. إذا كنت تستخدم مستودعاً جديداً، أنشئه خاصاً واتبع خطوات GitHub المعتادة. ثم راجع التغييرات وارفعها إلى الفرع الافتراضي:

```bash
 git status
 git add .
 git commit -m "Prepare HIWAR 0.3.4 private Android release"
 git push
```

## 2. إنشاء مفتاح التوقيع مرة واحدة

إذا كان لديك مفتاح مستخدم لتوقيع `com.hiwar.app`، استخدمه بدلاً من إنشاء مفتاح جديد؛ اختلاف التوقيع يمنع تثبيت التحديث فوق الإصدار السابق. احفظ نسخة احتياطية مشفرة من المفتاح وكلمات مروره في مكان آمن. لا تضع المفتاح في المستودع أو المحادثات أو مجلد المشروع.

لإنشاء مفتاح جديد عند الحاجة، استخدم JDK 17 في مجلد آمن خارج المشروع:

```bash
keytool -genkeypair -v -keystore hiwar-release.jks -storetype JKS -alias hiwar -keyalg RSA -keysize 3072 -validity 10000
```

أدخل كلمات المرور عند الطلب، ولا تضعها في الأمر. لتحويل الملف إلى Base64 (القيمة ليست تشفيراً ولا يجوز مشاركتها):

Linux / macOS:

```bash
base64 < hiwar-release.jks | tr -d '\n' > hiwar-release.base64
```

Windows PowerShell:

```powershell
[Convert]::ToBase64String([IO.File]::ReadAllBytes((Resolve-Path '.\hiwar-release.jks').Path)) | Set-Content -NoNewline hiwar-release.base64
```

في GitHub: Settings → Secrets and variables → Actions → Secrets → New repository secret. أضف:

| الاسم | القيمة |
|---|---|
| `KEYSTORE_BASE64` | كامل النص في ملف Base64 |
| `KEYSTORE_PASSWORD` | كلمة مرور ملف التوقيع |
| `KEY_ALIAS` | الاسم المختار (مثل hiwar) |
| `KEY_PASSWORD` | كلمة مرور المفتاح |

احذف نسخة Base64 المحلية بعد إضافة السر؛ احتفظ بالمفتاح الأصلي في مكان آمن. لا تستخدم مفتاح Debug ولا تخزن الأسرار في YAML. قصر صلاحيات الوصول للمستودع وأسراره على الأشخاص الموثوقين.

## 3. عنوان الخادم

في تبويب Variables في نفس إعدادات Actions، أضف متغيراً باسم `HIWAR_IDENTITY_ORIGIN` بقيمة عنوان خدمة Render الفعلي مثل `https://YOUR-SERVICE.onrender.com` (استبدل المثال بعنوانك الحقيقي بحروف صغيرة). يمكن أيضاً إدخال العنوان في حقل `internet_pilot_origin` عند التشغيل؛ له الأولوية. يُقبل كذلك نطاق Northflank أو Tailscale المسموح في المشروع. لا تستخدم مساراً أو منفذاً أو بيانات اعتماد. إذا تركت المدخل والمتغير فارغين يُبنى إصدار محلي Offline؛ لا يتم اختراع عنوان للخادم. لا يدعم Release شهادات localhost الاختبارية، ولا يتضمن بيانات اعتماد قاعدة البيانات.

## 4. تشغيل البناء

من Actions اختر **HIWAR private Android Release** ثم **Run workflow**، اختر الفرع الموثوق، فعّل `confirm_private_pilot` بعد قراءة التنبيه، ثم شغّل. لا يبدأ هذا المسار تلقائياً عند push. مسارات Debug السابقة تبقى موجودة.

البناء يجري اختبارات المصدر وRust وAndroid Core وLint، ويضمّن JNI لـ arm64-v8a وx86_64، ويفحص APK/AAB والتوقيع و16KB ELF alignment، ويختبر APK الموقّع على محاكي Android 15. عند تحديد خادم تجريبي، يشغّل أيضاً اختبارات الخادم المحلية المعزولة حسب نوعه. لا تُرفع أي حزمة توزيع إلا بعد نجاح جميع الخطوات. لا تُرفع حزمة AndroidTest الموقّعة ضمن ملفات التوزيع.

في صفحة التشغيل الناجح، قسم Artifacts، حمّل `HIWAR-0.3.4-private-release`، ثم فك الضغط:

- `HIWAR-private-release.apk`: للتثبيت المباشر على جهاز اختبار Android 12+ بمعالج ARM64 أو x86_64.
- `HIWAR-private-release.aab`: حزمة بناء يمكن استخدامها لاحقاً لمسار Google Play بعد استكمال متطلبات النشر والتدقيق. ليست APK قابلة للتثبيت مباشرة.
- `SHA256SUMS-distribution`: بصمات ملفات التوزيع؛ على Linux استخدم `sha256sum -c SHA256SUMS-distribution`.
- `ratchet-Cargo.lock`: اعتمادات Rust التي حُلّت في البناء، و`instrumentation-emulator.txt`: نتيجة اختبار المحاكي.

صلاحية Artifact سبعة أيام؛ خزّن النسخ اللازمة في مكان خاص. إذا فشل التشغيل لا تتجاوز الفحص، بل راجع سجل الخطوة الفاشلة. لا ترفع هذه الحزمة إلى الإنتاج العام قبل التدقيق المستقل واختبارات هاتفين فعليين ومراجعة سياسة Google Play. R8 غير مفعل حالياً لتجنب كسر JNI قبل اختبار قواعد keep. لم تتغير صلاحيات التطبيق أو خوارزميات التشفير أو واجهات الخادم.

## 5. البناء المحلي (Linux/WSL)

المتطلبات: Java 17 وGradle 8.9 وAndroid SDK 35 وBuild Tools 35.0.0 وNDK 28.2.13676358 وRust stable وcargo-ndk 4.1.2 والهدفان aarch64-linux-android وx86_64-linux-android. عيّن `ANDROID_HOME` ومسار المفتاح المطلق في `HIWAR_KEYSTORE_PATH`، وبقية متغيرات التوقيع الأربعة بحسب `scripts/build_release_apk.sh`. أدخل كلمات المرور بطريقة آمنة لا تظهر في تاريخ الأوامر. للإصدار المتصل بالخادم عيّن `ORG_GRADLE_PROJECT_hiwarIdentityOrigin` لعنوانك و`ORG_GRADLE_PROJECT_hiwarOlmReference=true` و`ORG_GRADLE_PROJECT_hiwarInternetPilot=true`. ثم:

```bash
bash scripts/build_release_apk.sh
```

بعد نجاح البناء، الحزمة محلياً في `dist/hiwar-private-release`؛ اختبار الجهاز منفصل وإلزامي قبل التوزيع. اختر جهازاً اختبارياً خالياً من البيانات المهمة، عيّن `ANDROID_SERIAL` ثم استخدم:

```bash
HIWAR_DISPOSABLE_DEVICE=1 bash scripts/test_release_apk_device.sh emulator
# أو على جهاز فعلي اختباري منفصل:
HIWAR_DISPOSABLE_DEVICE=1 bash scripts/test_release_apk_device.sh hardware
```

استخدم إعدادات الخادم نفسها عند الاختبار. لا ترفع APK الاختبارات الموقعة ولا تشاركها. إصدار Debug يبقى بمعرف `com.hiwar.app.dev` وRelease بمعرف `com.hiwar.app`؛ تثبيت Release ليس تحديثاً لتطبيق Debug ولا ينقل بياناته.
