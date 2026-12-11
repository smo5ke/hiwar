# حوار V2.1.2 — خطوات بناء أول APK تجريبي

للبناء في وضع Release الخاص والموقّع، استخدم [دليل Release 0.3.4](RELEASE-AR.md). هذا الدليل القديم يخص Debug.

**هذه حزمة كود وليست APK.** جرت محاولة البناء محلياً وتوقفت لعدم توفر أدوات Android وRust وفشل DNS. لم تُشغّل خدمة GitHub أو تُنشأ مستودعات من طرفنا.

## المسار الأسهل على Windows: GitHub Actions
1. فك ضغط الملف. استخدم مجلد `HIWAR` نفسه (يحتوي `android` و`.github`).
2. أنشئ مستودع GitHub خاصاً Private (من حسابك) بدون README أو ملفات ابتدائية. لا ترفع كلمات مرور أو مفاتيح أو بيانات حقيقية. يمكن استخدام GitHub Desktop أو Git من PowerShell؛ يجب أن تشمل عملية الرفع `.github/workflows/ratchet-lab.yml`.
3. في PowerShell داخل `HIWAR`، بعد تثبيت Git وتسجيل الدخول، نفذ التالي مع استبدال الرابط برابط المستودع الخاص بك:

```powershell
git init
git add .
git commit -m "HIWAR phase 2.1.2"
git branch -M main
git remote add origin https://github.com/YOUR-ACCOUNT/YOUR-PRIVATE-REPO.git
git push -u origin main
```

4. افتح Actions في المستودع. اختر **HIWAR verified debug build**. التشغيل يبدأ عند push أو يمكنك اختيار Run workflow. إن لم يظهر الخيار فراجع أن الملف موجود في الفرع الافتراضي وأن Actions مفعلة. قد تخضع الدقائق لحصة حسابك؛ راجع إعداداتها.
5. إن نجح المسار بالكامل يظهر Artifacts باسم `HIWAR-2.1.2-emulator-tested-debug`. حمّل الحزمة وفكها. الملف `HIWAR-debug.apk` تطبيق تجريبي، و`HIWAR-debug-androidTest.apk` حزمة اختبار وليست التطبيق الرئيسي، و`SHA256SUMS` للتحقق من النسخة و`ratchet-Cargo.lock` لمراجعة الاعتمادات. لا يوجد ضمان أن أول تشغيل خارجي سينجح؛ عند ظهور خطأ أرسل سجل الخطوة الفاشلة لمعالجته. لا تتجاوز فحصاً فاشلاً.
6. على هاتف اختبار منفصل يعمل Android 12+ ومعالج ARM64، ثبت APK الرئيسي فقط. لا تستخدم معلومات حساسة. اضبط قفل شاشة النظام أولاً؛ التطبيق يشترط Keystore عتادياً ولا يفتح الخزنة إن لم يتوفر. جرب PIN وفتح وإغلاق الخزنة ومختبر Double Ratchet من الإعدادات. لا توجد محادثات شبكية فعلية في هذه النسخة.

## بديل محلي (Linux أو WSL مع شبكة وأدوات Linux)
ثبت JDK 17 وGradle 8.9 وRust stable وAndroid SDK Platform 35 وBuild Tools 35.0.0 وNDK 28.2.13676358. اضبط JAVA_HOME وANDROID_HOME/PATH. ثم من جذر المشروع:

```bash
rustup target add aarch64-linux-android x86_64-linux-android
cargo install cargo-ndk --locked --version 4.1.2
export ANDROID_NDK_HOME="$ANDROID_HOME/ndk/28.2.13676358"
./scripts/build_debug_apk.sh
```

إذا نجح ينتج `dist/hiwar-2.1.2/HIWAR-debug.apk` (فحص بناء فقط). على محاكي اختباري منفصل، استخدم Linux adb مع اختيار الرقم التسلسلي الصحيح:

```bash
export ANDROID_SERIAL=emulator-5554
HIWAR_DISPOSABLE_DEVICE=1 ./scripts/test_debug_apk_device.sh emulator
```

ولاختبار جهاز مادي منفصل اختر رقمه التسلسلي ثم `HIWAR_DISPOSABLE_DEVICE=1 ./scripts/test_debug_apk_device.sh hardware`. يستخدم السكربت adb install -r؛ قد يستبدل إصدار الاختبار المثبت، لذا لا تستخدم جهازاً به بيانات مهمة. إعداد البصمة وPIN يحتاج اختباراً يدوياً إضافياً. تحقق من سجل الجهاز ومن بصمات SHA256. البيئة المحلية وWSL قد تتطلب إعداد USB/adb منفصلاً؛ GitHub أسهل لمسار المحاكي.

لا تعتمد النسخة للتوزيع أو المحادثات الحساسة. لا تزال مكتبة Olm وتجهيز Android بحاجة إلى نجاح البناء، وفحص الاعتمادات والتدقيق الأمني. لا تعطّل سياسات الأجهزة أو التشفير لحل مشكلة في الاختبار.
