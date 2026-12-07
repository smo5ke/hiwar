# حوار 2.1.4A — التحديث الشبكي الأول

هذه حزمة تطوير، وليست APK جديداً أو محادثات فعلية عبر الإنترنت. أضيف مسار خادم مرجعي للاختبار المحلي، واختُبر نقل بيانات اختبارية موقعة عبر HTTPS. لم يُختبر تشفير Olm الفعلي بين هاتفين. بقيت الواجهات والتشفير القديم وإصلاح لوحة المفاتيح دون تغيير. لا تستخدم الخدمة العامة أو بيانات حقيقية.

## التحديث على GitHub من PowerShell
فك ضغط حزمة UPDATE داخل جذر المستودع الحالي. لا تستبدل المستودع الكامل إذا كانت لديك تعديلات خاصة. نفّذ:

```powershell
git add -- backend/identity_api/app.py backend/identity_api/__main__.py backend/identity_api/olm_relay.py android/core/src/main/kotlin/com/hiwar/core/IdentityTransport.kt android/core/src/main/kotlin/com/hiwar/core/OlmReferenceWire.kt tests/test_olm_reference.py tests/kotlin/OlmReferenceChecks.kt tests/kotlin/olm_reference_vectors.txt scripts/test_olm_reference_core.sh scripts/test_olm_reference_https.py .github/workflows/olm-reference.yml docs/PHASE_2_1_4_REPORT.md protocol/OLM_REFERENCE.md PHASE-2.1.4-AR.md phase214-relay-results.txt phase214-kotlin-results.txt phase214-https-results.txt phase214-identity-regression.txt
git diff --cached --stat
git commit -m "Add opt-in Olm reference relay and signed wire tests"
git push origin main
```

في Actions اختر HIWAR Olm reference transport. سيختبر الخادم المحلي، وليس بناء APK أو اختبار هاتفين. مسار HIWAR verified debug build السابق باقٍ كما هو. لا حاجة لتثبيت APK جديد لمجرد اختبار واجهة الخادم هذه.
