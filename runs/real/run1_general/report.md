# סוכני AI בהשכלה גבוהה: ממצאים, סיכונים ומסקנות לפיילוט בישראל

## מבוא ושאלת המחקר

המחקר נועד לספק בסיס להחלטת הנהלה על פיילוט של סוכני AI במוסד להשכלה גבוהה בישראל. התחום נבדק בהשכלה גבוהה בלבד, כלומר אוניברסיטאות ומכללות, ללא חינוך לגיל הרך, יסודי או תיכון. טווח הזמן הוא 2024-2026, והדגש הוא על תוצאות מדידות: למידה, ציונים, שימור, עומס מרצים והחזר על השקעה (ROI). המחקר בודק גם את סוגי הסוכנים הרלוונטיים, את הסיכונים (פרטיות, הטיה, אבטחת מידע), את העלויות ומודלי ההטמעה, ואת מסגרות הרגולציה בישראל ובעולם, וכן משווה בין מוצרים מסחריים לפיילוטים אקדמיים.

## שיטה והיקף

הממצאים מבוססים על שבע סדרות חיפוש. רוב המקורות הם סקירות ספרות, מחקרים קטנים, טיוטות (preprints), תקצירים, בלוגים של ספקים וכתבות עיתונאיות. חלק ממקורות הרגולציה מגיעים מבלוגים של יועצים ולא מהגופים הרשמיים. לכן יש להתייחס לנתונים המספריים כאל אינדיקציה, ולבדוק את המקורות המקוריים לפני הסתמכות עליהם. הממצאים מסומנים לפי מזהי המקורות, למשל [S2][S8].

## ממצאים

### סוגי סוכנים בהשכלה גבוהה

המקורות מחלקים את השימושים בסוכני AI לארבע קבוצות עיקריות: הוראה ולמידה מותאמת (עוזרי הוראה ומדריכים אישיים), הערכה ומשוב, תכנון הוראה, וניהול מנהלה [S21][S24][S29]. סקירה שיטתית על הערכה בעזרת AI מונה הערכה אוטומטית ומשוב כשימושים מרכזיים, לצד הדרכה חכמה וניתוח למידה [S24]. סקירה של סוכני LLM מכסה הדרכה, הערכה, תכנון תוכנית לימודים ומעורבות לומדים [S21]. לפי פרספקטיבה על מערכות סוכנים, היישומים המוקדמים הם בעיקר כלים חד-תכליתיים, כמו ציון, תזמון והמלצות [S29].

בסקירה משנת 2025 על 21 מחקרים נמצא ש-LLM יכולים לייצר משוב אישי ולתמוך בהערכה עקבית והוגנת, בתנאי שיש בקרה אנושית [S26]. הערכה אחת השוותה סוכן הדרכה מבוסס LLM לעוזרי הוראה אנושיים וקיבלה ציון תועלת של 4.0 מתוך 5 לעומת 4.2 לעוזרי ההוראה האנושיים [S21]. הצעה אחת משלבת הערכה של סוכן עוזר הוראה עם בוררות של מרצה, כך שסטודנטים יוכלו לערער על ציונים [S27]. סקירה נוספת מעלה שסוכני כתיבה עלולים להגזים בתיקון, וששיטות הדרכה אדפטיביות עלולות לתת תשובות ישירות במקום ללמד חשיבה [S28].

### ראיות על למידה וציונים במחקרים מבוקרים

המחקר המבוקר הרחב ביותר שנמצא הוא ניסוי אקראי שנערך בסמסטר סתיו 2025 באוניברסיטה ציבורית גדולה בארה״ב. בניסוי הוקצו מרצים, לא סטודנטים, לשתי קבוצות: הצעת מדריך AI משולב בקורס, או המשך ההוראה הרגילה. השתתפו בו 2,379 סטודנטים לתואר ראשון ו-30 מרצים [S70]. הכלי היה צ׳אטבוט של האוניברסיטה, בדומה ל-ChatGPT, שהונחה להסתמך על חומרי הקורס [S70]. בקרב סקשנים של אותו קורס, הגישה למדריך הפחיתה את ציון הסיום ב-0.37 סטיית תקן, ואת ההשתתפות במערכת ה-LMS ב-0.90 סטיית תקן [S75]. על פני כל הקורסים, ההשפעה על הציונים הייתה קטנה יותר, בין 0.27 ל-0.37 סטיית תקן, לפי גרסת המאמר [S75]. רק כ-15% מהסטודנטים השתמשו בכלי [S76]. אומדן הפגיעה בציונים של סטודנטים מדור ראשון היה גבוה פי יותר משניים מזה של סטודנטים שהוריהם למדו באוניברסיטה [S55]. זהו מאמר עבודה שלא עבר ביקורת עמיתים [S76], ולכן יש לאמת את המספרים מול המאמר המקורי.

מחקרים מבוקרים אחרים נותנים תוצאות מעורבות או חיוביות, אך בעיצובים שונים. ניסוי של הרווארד בפיזיקה כלל 194 סטודנטים, ופורסם ב-Scientific Reports ביוני 2025. הוא השווה מדריך AI מותאם אישית לשיעור פעיל בכיתה. הסטודנטים שלמדו עם המדריך המובנה למדו יותר ובזמן קצר יותר [S55][S74]. התוצאה הזו מתייחסת לקורס אחד באוניברסיטה סלקטיבית מאוד, ולכן אינה מלמדת על כלל המוסדות [S55]. ניסוי רנדומלי באוניברסיטת ג׳ינאן מצא שקבוצת ChatGPT קיבלה ציון גבוה ב-0.40 סטיית תקן במבחן ללא עזרים בן 214 שאלות באורתופדיה [S72]. ניסוי בנוטינגהאם לא מצא הבדל מקבוצת הביקורת במבחן ללא עזרים (0.04 סטיית תקן בגישה חופשית, ו-0.12- בגישה מודרכת), וסטודנטים עם AI ניסו פחות שאלות תרגול [S72]. בקורס פייתון גרמני נמדדו השפעות של 0.25 ו-0.42 סטיית תקן, אך אף אחת מהן לא הייתה מובהקת בנפרד [S72]. ניסוי רנדומלי גדול יותר, שנרשם מראש ונערך ב-19 אוניברסיטאות על 7,200 סטודנטים, מצא עליות של 0.26 סטיית תקן ברמת הכיתה ו-0.32 ברמת הסטודנט. הלמידה נמדדה במבחנים עם ציונים לא מעוגלים, מבחנים שקשה להעביר בעזרת AI, ורובם בפיקוח ובנוכחות [S90]. ניסוי שדה עם 334 סטודנטים מצא עלייה של 0.23 סטיית תקן, וגישה חופשית לכלי הניבה תוצאות טובות יותר מגישה מוגבלת [S88]. מחקר על מודל למידה של AI מסחרי השווה אותו להוראה בהנחיית מרצה בקורסי AI [S78]. ניסוי של Khan Academy עם Khanmigo מצא עלייה מתונה בהישגים, אך שימוש מוגבל ומתמשך במדריך [S75].

מה שמבדיל בין התוצאות הוא עיצוב הכלי. הסבר מוצע הוא שמדריך שמשולב בהוראה ומבוסס על תוכן הקורס עדיין לא עזר, וקשור לציונים נמוכים יותר, כאשר אינו מובנה [S74]. המדריך בניסוי השלילי נטה לתת תשובות ישירות ולא הדרכה מודרכת [S76]. מדריך מבוסס רמזים הימנע את הירידה שנראתה עם צ׳אטבוטים פתוחים [S74]. הרעיון המרכזי הוא שהשיפורים נובעים מאילוצים פדגוגיים מכוונים, ולא מיכולת של המודל לענות על שאלות [S83]. כמו כן, שיפור במבחנים שמוטמעים בכלי עלול להציג למידה גבוהה מהמציאות [S62]. חשוב גם לשים לב לקבוצת הביקורת: בחלק מהמחקרים, קבוצת ה״ללא AI״ השתמשה בכלים אחרים [S62].

### שימור וציוני מעבר

לא נמצא פיילוט אוניברסיטאי שמדווח על שימור (retention) וגם על שיעורי עמידה במבחנים עבור מדריך AI יוצר. הניסוי הרנדומלי שתואר לעיל מצא ירידה בציונים וירידה בהשתתפות בפעילויות המקוונות, ללא שיפור בשיעורי הגשת תרגילים, עם הפגיעה הגדולה ביותר בקרב סטודנטים מדור ראשון [S61][S68]. בפיילוט של חקר המים בארגנטינה, שיעור העמידה הראשוני היה 0%, בעקבות שימוש שטחי ב-ChatGPT ובעיות יושרה. לאחר עיצוב מחדש עם בקרות תהליך מחמירות, הציון החציוני הגיע ל-88 מתוך 100 [S52]. פיילוט שהשתמש ב-AI לעיצוב מחדש של חומרי קורס מקוון, ולא כמדריך, דיווח על עלייה של 6% בשיעורי העמידה ועל השפעה חיובית מוערכת של 3 עד 13% על התמדה לסמסטר הבא [S50]. מחקר אחר באוניברסיטה אמריקאית גדולה לא מצא שינוי מובהק בשיעורי הכישלון לאחר השקת ChatGPT [S53]. הצ׳אטבוט הטקסטואלי של Georgia State, שמצוטט לעיתים קרובות בהקשר של שימור, הראה עלייה גדולה בקרב סטודנטים מדור ראשון, אך הוא עוזר קורס ולא מדריך AI יוצר [S58]. ניסוי בפיילוט הוראה בפקולטה לרפואה ב-Georgetown נמצא בספרות, אך התוצאות שלו לא נמצאו במקורות שנאספו [S73].

### עומס מרצים, זמן ועלויות

חיסכון בזמן הוא התועלת שמצוינת הכי הרבה למרצים. בסקירה משנת 2024 הוא הופיע ב-26 מתוך 85 עבודות [S10]. במחקר של 16 שבועות על 15 מרצי פיזיקה ב-7 אוניברסיטאות, הזמן המנהלי השבועי ירד בכל הקבוצות: השמרנים מ-27 ל-18 שעות, חובבי ה-AI מ-11 ל-4 שעות, והספקנים מ-33 ל-27 שעות. המחברים ציינו שהמחקר לא מדד איכות הוראה או למידה של סטודנטים [S8]. מחקר מעין-ניסויי על משוב לתואר ראשון מצא ש-AI שיפר את תדירות התיקונים וזמן האספקה, בלי לפגוע בביצועים האקדמיים, וש-עומס המרצים ירד באופן ניכר [S2]. מקרה בהכשרה מקצועית דיווח על פחות שאלות חוזרות של סטודנטים לאחר שצ׳אטבוט טיפל בשאלות הבסיסיות [S3]. סוכן מרובה-שלבים לעיצוב הוראה נועד להפחית עומס הוראה, אך רק רשימת המקורות שלו נשלפה, ולכן התוצאות שלו אינן מאומתות [S23].

הראיות על חיסכון מוגבלות. שאלון שהזמינה אוניברסיטה דיווח על חיסכון עצמי של כ-6.5 שעות בשבוע, אך המוסד קידם בו תוכנית תואר משלו [S6]. סקר של D2L, חברה לטכנולוגיות למידה, מצא שבקרב משתמשים יומיים ב-AI, 36% דיווחו על ירידה בעומס ו-26% על עלייה. בקרב כלל המרצים, 38% אמרו שהעומס עלה ו-11% אמרו שירד. העבודה הנוספת נבעה בעיקר מניטור העתקות ומעיצוב מחדש של מבחנים [S9]. לכן, החיסכון מרוכז במשימות מנהליות ומשוב, ועדיין לא הוכח שהוא משפר למידה [S2][S8].

לגבי עלויות וROI, לא נמצא מחקר שמשווה בין עלויות רישיון והכשרה לערך זמן המרצה שנחסך. לכן לא ניתן לגזור נתון של ROI מהמקורות הנוכחיים [S9][S10].

### סיכוני פרטיות, אבטחה והטיה

המקורות מתארים את FERPA כמסגרת המשפטית המרכזית בארה״ב. הדבקת נתוני סטודנטים מזהים בכלי AI של צד שלישי עלולה להיחשב חשיפה לא מורשית [S17]. לפי ההסדר של ״פקיד בית ספר״ (school official exception), ספק נחשב מורשה רק אם הוא מבצע שירות שהצוות היה מבצע בעצמו, נשלט על ידי המוסד ומציית לכללי השימוש והעברה הלאה של FERPA. השם ״AI חינוכי״ לא פוטר מהדרישות הללו [S19]. מקור אחד טוען ש-FTC Safeguards Rule חל על סוכנים שנוגעים בנתוני סיוע כלכלי, ושחוקי אבטחת מידע של מדינות חלים גם הם, אם כי מספר המדינות (כ-21) לא אומת [S18].

סוכנים שניגשים לנתוני סטודנטים או לכלים של צד שלישי עלולים לחשוף מידע מזהה [S14]. אוניברסיטאות מחזיקות גם נתוני מחקר וקניין רוחני, שעלולים לצאת דרך קריאה בודדת לכלי ללא עקבות ביקורת [S18]. שימוש של צוות בכלי AI צרכניים עם נתוני סטודנטים, המכונה shadow AI, הוא חשש חוזר [S16]. המקורות ממליצים על הרשאות מינימליות עם הגבלת מטרה [S12], על בדיקה האם הספק משתמש בנתונים לאימון מודלים משותפים [S11], ועל פיקוח אנושי משמעותי. לפי מקור אחד, סוכנים אוטונומיים לא צריכים לפעול כאשר לא ניתן לשלוט בסיכוני פרטיות או יושרה [S20]. סיכוני הטיה מתוארים גם במודלים של קבלה ורישום, שהמקורות ממליצים לבדוק בביקורת עצמאית [S17], וגם בהטיה אלגוריתמית שנובעת מנתוני עבר פגומים [S16]. הערכה אוטומטית עלולה לפגוע בסטודנטים שהשפה האנגלית אינה שפת האם שלהם [S19]. עם זאת, לא נמצאו מחקרים אמפיריים ישראליים שמודדים את ההטיות האלה.

### רגולציה ומדיניות

בישראל לא נמצא מסמך של המועצה להשכלה גבוהה (מל״ג) או של הוועדה לתכנון ולתקצוב (ות״ת) שקובע הנחיות מחייבות ל-AI באוניברסיטאות לשנים 2024-2025. הממצאים הישראליים עוסקים במימון ובתוכניות. מל״ג וות״ת השיקו את Academia 360 ב-2024 לעדכון תוכניות לתואר ראשון לשוק העבודה [S34]. יושב ראש ות״ת, עמי מויאל, ציין 100 מיליון שקל להכשרת סגל אקדמי, בהתאמה של המוסדות, וקרא ל-AI להיות הזדמנות ולא איום [S36]. בשנים 2026-2028 הוקצו כ-490 מיליון שקל לתשתית מחשוב-על לבינה מלאכותית באקדמיה, ואושרו שישה תארים חדשים בתחום לשנת הלימודים 2026-27, עם כ-800 סטודנטים נוספים [S33]. מל״ג וות״ת פועלות גם במסגרת פורום Telem התומך בתוכנית הלאומית לבינה מלאכותית [S32][S31]. מקורות אלה אינם עוסקים בתוצאות מדידות, בעומס, ב-ROI או במסגרות סיכון לסוכני AI בהשכלה גבוהה.

באירופה, נספח III לחוק הבינה המלאכותית של האיחוד האירופי (AI Act) מגדיר ארבעה שימושים בחינוך כ״סיכון גבוה״: החלטות קבלה, הערכת תוצאות למידה, הערכת רמת ההשכלה שאליה אדם יכול להגיע, וניטור התנהגות אסורה במבחנים [S45]. ניתוח מ-Frontiers מציין שחובות הסיכון הגבוה תלויות בייעוד השימוש, ולכן שימוש כללי באוניברסיטה אינו בהכרח סיכון גבוה [S40][S49]. מדריך אחד טוען שציון אוטומטי שמכריע בציונים הוא סיכון גבוה [S48]. צ׳אטבוט לסטודנטים שעונה על שאלות קבלה או קורסים אינו סיכון גבוה בטיוטה, אך דורש גילוי לפי סעיף 50(1) [S42]. המקורות חלוקים לגבי מועדי היישום: לפי אחד, חובות נספח III נכנסות לתוקף ב-2 באוגוסט 2026 [S45], ולפי אחר הן נדחו ל-2 בדצמבר 2027 במסגרת תיקון ״Digital Omnibus״ [S44]. לא ניתן היה לאמת את התיקון ממקור רשמי של האיחוד האירופי, ולכן יש לבדוק את Regulation (EU) 2024/1689 ב-EUR-Lex לפני החלטה.

### מוצרים מסחריים לעומת פיילוטים אקדמיים

ההשוואה נשארה דלה. לא נמצא פיצול ברור בין כלים מסחריים לכלים שפותחו באוניברסיטה. התוצאות תלויות יותר בעיצוב הכלי ובאופן מדידת הלמידה [S62]. לכלים מסחריים או כלליים, הניסוי של University of Maryland דווח רק בכתבות משניות ולא במאמר עצמו, ומצא ירידה של 0.37 סטיית תקן בציון הסיום [S62]. הכלים שפותחו באקדמיה (כמו הרווארד) נבדקו בניסויים מובנים יותר, אך גם הם בקורסים מוגבלים [S91][S82][S87]. הפער המרכזי בין הכלים נובע מאופן ההטמעה: כלי פתוח עם גישה חופשית מול כלי מובנה עם הדרכה ומשימות [S59][S65].

## מסקנות

מהממצאים עולה שסוכני AI יכולים לחסוך זמן למרצים, בעיקר במשימות מנהליות ובמשוב, אך עדיין לא הוכח שהם משפרים למידה או שימור בהשכלה גבוהה בצורה עקבית. כדי שסוכן ישפר למידה נראה שהוא צריך להיות מובנה פדגוגית: מבוסס על חומרי הקורס, מציע רמזים ולא תשובות ישירות, ומשולב בהוראה. צ׳אטבוט כללי שמופעל בלי מבנה כזה עלול להוריד ציונים ומעורבות. מבחינת המלצה להנהלה, יש בסיס לפיילוט מתוכנן ומבוקר, אך לא לפריסה רחבה לפני שיוגדרו מדדים, קבוצת ביקורת ומנגנון הגנה על פרטיות.

## הנחות

המחקר מניח שהמוסד הוא אוניברסיטה או מכללה בישראל, ושהמטרה היא המלצה להנהלה לפיילוט ולא בחירת ספק. מניחים שמדדי התוצאה הם למידה, ציונים, שימור, עומס מרצים ו-ROI. סוגי הסוכנים שנכללו הם עוזרי הוראה, מדריכי למידה אישיים, סוכני הערכה ומשוב, וסוכני ניהול מנהלה, כי המשתמש לא ציין אחרת. מניחים שהראיות הבינלאומיות רלוונטיות לישראל כהשוואה בלבד, וכי התוצאות מהמקורות שנאספו מייצגות באופן סביר את הספרות.

## מגבלות ופערי מידע

המגבלות העיקריות הן איכות הראיות וכיסוי החיפוש. רוב המקורות הם בלוגים של ספקים, תקצירים, כתבות משניות, טיוטות או מחקרים קטנים. הניסוי הרנדומלי הגדול ביותר הוא מאמר עבודה שלא עבר ביקורת עמיתים, ויש בו אי-התאמות בין מקורות בדיווח המספרים [S70][S75][S76]. מחקרים מבוקרים רבים נערכו בקורס אחד, באוניברסיטה סלקטיבית, או בתחומים כמו תכנות ורפואה, ולכן ההכללה לתחומים אחרים אינה בטוחה [S25][S55]. ההבדלים בין התוצאות (ירידה בציונים מול עלייה) אינם מוסברים במלואם, ולכן יש להציג אותם כחוסר ודאות, ולא להכריע ביניהם ללא ראיות נוספות.

פערי המידע הבאים נותרו פתוחים: לא נמצאו מחקרים על ROI מבוסס, על שימור או שיעורי עמידה בפיילוטים אוניברסיטאיים מדווחים, או על עלויות רישיון והכשרה בהשוואה לערך הזמן שנחסך. לא נמצאה הנחיה רשמית של מל״ג או ות״ת בנושא AI באוניברסיטאות, ולא נבדקו מדיניות של אוניברסיטאות ישראליות ספציפיות. דיווחים על סיכוני יושרה אקדמית ופרטיות נבדקו רק בצורה חלקית. המדיניות האירופית נבדקה מכמה מקורות לא רשמיים, וצריכה אימות מול מקור רשמי.

## המלצה להנהלה

מומלץ לאשר פיילוט מוגבל, מתוכנן ומבוקר, ולא פריסה רחבה. הפיילוט צריך להשוות בין קבוצות שמקבלות סוכן מובנה פדגוגית לבין קבוצות ביקורת, ולמדוד ציונים, השתתפות, שימור, שעות עומס מרצים ועלות. יש להגדיר לפני ההתחלה את הכללים: גישה מוגבלת לנתונים, בדיקת תנאי הספק לגבי אימון מודלים, ביקורת הטיה, ותהליך אישור פיקוח אנושי. יש לבדוק את מסגרת ה-AI Act אם הכלי נוגע בציונים או בקבלה.

## שאלות להמשך מחקר

אילו תוצאות מדידות יש לפיילוטים אוניברסיטאיים ישראליים בשימור ובשיעורי עמידה? מהי העלות המלאה של רישיון, הכשרה ותחזוקה, ביחס לערך זמן המרצים? אילו הנחיות ממליצות מל״ג וות״ת לגבי פרטיות ו-AI באוניברסיטאות? האם ניתן לאמת את מועד התיקון של האיחוד האירופי ואת תוצאות הניסוי של Georgetown?

## מקורות

- **[S2]** [(PDF) Developing and Evaluating Generative AI Agents for Personalized Feedback in Higher Education](https://www.researchgate.net/publication/401655628_Developing_and_Evaluating_Generative_AI_Agents_for_Personalized_Feedback_in_Higher_Education)  
  שאילתה: `generative AI teaching assistant instructor workload time savings cost return on investment higher education 2024 2025 study`
- **[S8]** [Effects of ChatGPT on administrative workload and teaching efficiency in University physics education](https://link.springer.com/article/10.1007/s44217-026-02549-9)  
  שאילתה: `generative AI teaching assistant instructor workload time savings cost return on investment higher education 2024 2025 study`
- **[S21]** [AI-Powered Educational Agents: Opportunities, Innovations, and Ethical Challenges](https://www.mdpi.com/2078-2489/16/6/469)  
  שאילתה: `AI agents in higher education types teaching assistant tutoring assessment feedback administrative 2024 2025 review universities colleges`
- **[S24]** [(PDF) AI-assisted assessment in higher education: A systematic review](https://www.researchgate.net/publication/387889590_AI-assisted_assessment_in_higher_education_A_systematic_review)  
  שאילתה: `AI agents in higher education types teaching assistant tutoring assessment feedback administrative 2024 2025 review universities colleges`
- **[S29]** [Agentic AI Ecosystems in Higher Education: A Perspective on AI Agents to](https://arxiv.org/pdf/2605.14266)  
  שאילתה: `AI agents in higher education types teaching assistant tutoring assessment feedback administrative 2024 2025 review universities colleges`
- **[S26]** [(PDF) Generative AI in Assessment and Feedback Generation in Higher Education: A Systematic Review](https://www.researchgate.net/publication/395835574_Generative_AI_in_Assessment_and_Feedback_Generation_in_Higher_Education_A_Systematic_Review)  
  שאילתה: `AI agents in higher education types teaching assistant tutoring assessment feedback administrative 2024 2025 review universities colleges`
- **[S27]** [Findings of the Association for Computational Linguistics: EMNLP 2025, pages](https://aclanthology.org/2025.findings-emnlp.743.pdf)  
  שאילתה: `AI agents in higher education types teaching assistant tutoring assessment feedback administrative 2024 2025 review universities colleges`
- **[S28]** [(PDF) The Future of AI Agents in Higher Education: The Automation of Learning](https://www.researchgate.net/publication/394249334_The_Future_of_AI_Agents_in_Higher_Education_The_Automation_of_Learning)  
  שאילתה: `AI agents in higher education types teaching assistant tutoring assessment feedback administrative 2024 2025 review universities colleges`
- **[S70]** [AI tutoring lowers student performance and engagement. Or does it?](https://brendanbartanen.substack.com/p/ai-tutoring-lowers-student-performance)  
  שאילתה: `AI chatbot tutor course students exam grades controlled study university 2025`
- **[S75]** [The Effects of Course-Integrated AI Tutoring on Student Performance and Engagement: A Randomized University Trial](https://edworkingpapers.com/sites/default/files/ai26-1598.pdf)  
  שאילתה: `AI chatbot tutor course students exam grades controlled study university 2025`
- **[S76]** [UMD randomized trial links GPT-4o study bot to lower grades](https://vibegraveyard.ai/story/university-of-maryland-gpt4o-ai-tutor-lower-grades-trial/)  
  שאילתה: `AI chatbot tutor course students exam grades controlled study university 2025`
- **[S55]** [AI Tutoring Study of 2,379 Students Finds Lower Final Grades](https://for.you.com/posts/ai-tutoring-study-of-2-379-students-finds-lower-final-grades-31c582c1)  
  שאילתה: `university pilot generative AI tutor student retention pass rates evaluation results`
- **[S74]** [AI tutors in higher education: what the research shows](https://acemate.ai/en/blog/ai-tutors-higher-education-research/)  
  שאילתה: `AI chatbot tutor course students exam grades controlled study university 2025`
- **[S72]** [Experimental Evidence on the Learning Impact of Generative AI](https://arxiv.org/pdf/2607.08849)  
  שאילתה: `AI chatbot tutor course students exam grades controlled study university 2025`
- **[S90]** [Instructor-designed AI improves learning in a randomized trial across 19 universities](https://arxiv.org/html/2611.19099v1)  
  שאילתה: `commercial AI tutoring product vs university-developed pilot evaluation higher education learning gains`
- **[S88]** [AI Tutoring Enhances Student Learning Without Crowding Out Reading Effort](https://rationality-and-competition.de/wp-content/uploads/discussion_paper/557.pdf)  
  שאילתה: `commercial AI tutoring product vs university-developed pilot evaluation higher education learning gains`
- **[S78]** [Do AI Learning Modes Improve Learning Outcomes? An Empirical Study in AI Education](https://arxiv.org/pdf/2612.22620)  
  שאילתה: `commercial AI tutoring product vs university-developed pilot evaluation higher education learning gains`
- **[S83]** [What the Harvard AI Tutor Trial Really Showed (and What It Means for Question Banks)](https://www.iatrox.com/blog/harvard-ai-tutor-trial-what-it-showed-question-banks)  
  שאילתה: `commercial AI tutoring product vs university-developed pilot evaluation higher education learning gains`
- **[S62]** [Does AI Tutoring Work? What the 2026 Trials Show](https://theaieducator.io/insights/posts/does-ai-tutoring-work)  
  שאילתה: `university pilot generative AI tutor student retention pass rates evaluation results`
- **[S61]** [The Effects of Course-Integrated AI Tutoring on Student Performance and Engagement: A Randomized University Trial](https://edworkingpapers.com/ai26-1598)  
  שאילתה: `university pilot generative AI tutor student retention pass rates evaluation results`
- **[S68]** [AI Tutors, Algebra and Kids in Care](https://www.connect-education.com/post/education-research-roundup-october-21-2026)  
  שאילתה: `university pilot generative AI tutor student retention pass rates evaluation results`
- **[S52]** [The AI Tutor in Engineering Education: Design, Results, and Redesign of an Experience in Hydrology at an Argentine University](https://arxiv.org/pdf/2510.22279)  
  שאילתה: `university pilot generative AI tutor student retention pass rates evaluation results`
- **[S50]** [Generative Artificial Intelligence Driving More Efficient and Effective Course Optimizations](https://ieeexplore.ieee.org/abstract/document/10747947)  
  שאילתה: `university pilot generative AI tutor student retention pass rates evaluation results`
- **[S53]** [Generative AI Availability, Grades, and Student Satisfaction at a Large University](https://arxiv.org/pdf/2607.21534)  
  שאילתה: `university pilot generative AI tutor student retention pass rates evaluation results`
- **[S58]** [10 Successful Use Cases of AI in Higher Education](https://zenphi.com/ai-use-cases-in-higher-education/)  
  שאילתה: `university pilot generative AI tutor student retention pass rates evaluation results`
- **[S73]** [ChatGPT as a Learning Tool for Medical Students: Results From a Randomized Controlled Trial](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12248138/)  
  שאילתה: `AI chatbot tutor course students exam grades controlled study university 2025`
- **[S10]** [Frontiers](https://www.frontiersin.org/journals/education/articles/10.3389/feduc.2026.1893124/full)  
  שאילתה: `generative AI teaching assistant instructor workload time savings cost return on investment higher education 2024 2025 study`
- **[S3]** [From Co-Design to Metacognitive Laziness: Evaluating Generative AI in Vocational Education](https://arxiv.org/pdf/2512.12306)  
  שאילתה: `generative AI teaching assistant instructor workload time savings cost return on investment higher education 2024 2025 study`
- **[S23]** [Instructional Agents: Reducing Teaching Faculty Workload through Multi-Agent Instructional Design](https://arxiv.org/pdf/2508.19611)  
  שאילתה: `AI agents in higher education types teaching assistant tutoring assessment feedback administrative 2024 2025 review universities colleges`
- **[S6]** [ChatGPT for Teachers: Workload Reduction & Burnout Relief](https://degree.astate.edu/online-programs/chatgpt-workload-burnout-reduction/)  
  שאילתה: `generative AI teaching assistant instructor workload time savings cost return on investment higher education 2024 2025 study`
- **[S9]** [Faculty Workload can Drop with Daily AI Use - eCampus News](https://www.ecampusnews.com/news/2025/06/12/faculty-workload-can-drop-with-daily-ai-use/)  
  שאילתה: `generative AI teaching assistant instructor workload time savings cost return on investment higher education 2024 2025 study`
- **[S17]** [AI in Higher Education: Risks and Guardrails — The AI Table](https://www.theaitable.org/blog/ai-in-higher-education)  
  שאילתה: `student data privacy bias information security risks AI agents universities higher education policy 2024 2025`
- **[S19]** [AI Agents in Higher Education: How Universities Use Them and Where It Gets Risky](https://www.easygrader.net/blog/ai-agents-in-higher-education)  
  שאילתה: `student data privacy bias information security risks AI agents universities higher education policy 2024 2025`
- **[S18]** [Securely Adopt AI Agents in Education](https://aurascape.ai/answers/securely-adopt-ai-agents-education/)  
  שאילתה: `student data privacy bias information security risks AI agents universities higher education policy 2024 2025`
- **[S14]** [Agentic AI on Campus: Thought Leadership - Redefining Trust, Policy, and Cyber Resilience in Higher Education - Talion](https://talion.net/thought-leadership/agentic-ai-on-campus-redefining-trust-policy-and-cyber-resilience-in-higher-education/)  
  שאילתה: `student data privacy bias information security risks AI agents universities higher education policy 2024 2025`
- **[S16]** [Ethical AI & Student Data Privacy in Higher Ed: A 2026 Guide](https://www.hurix.com/blogs/ethical-ai-data-privacy-navigating-the-complex-regulatory-landscape-of-student-data-in-higher-ed/)  
  שאילתה: `student data privacy bias information security risks AI agents universities higher education policy 2024 2025`
- **[S12]** [AI agent least privilege: Why higher Ed governance still falls short](https://www.manageengine.com/insights/artificial-intelligence/ai-agent-least-privilege?type=1)  
  שאילתה: `student data privacy bias information security risks AI agents universities higher education policy 2024 2025`
- **[S11]** [Artificial Intelligence in Education: Striking a Balance between Innovation & Privacy - Edly](https://edly.io/blog/artificial-intelligence-in-education-and-privacy-concerns/)  
  שאילתה: `student data privacy bias information security risks AI agents universities higher education policy 2024 2025`
- **[S20]** [How Should Universities Respond to Agentic AI in Higher Education in 2026?](https://academicreviewpro.com/knowledge/how_should_universities_respond_to_agentic_ai_in_higher_education_in_2026.php)  
  שאילתה: `student data privacy bias information security risks AI agents universities higher education policy 2024 2025`
- **[S34]** [The Blogs: What MIT Can Learn from Israel’s Public Colleges About AI](https://blogs.timesofisrael.com/what-mit-can-learn-from-israels-public-colleges-about-ai/)  
  שאילתה: `Israel Council for Higher Education CHE Planning and Budgeting Committee artificial intelligence policy universities guidelines 2024 2025; EU AI Act high-risk education higher education guidance`
- **[S36]** [AI boom drives shift toward engineering in Israeli universities](https://www.clevelandjewishnews.com/jns/ai-boom-drives-shift-toward-engineering-in-israeli-universities/article_a8d4aab7-bec5-5f1d-becc-73effc341166.html)  
  שאילתה: `Israel Council for Higher Education CHE Planning and Budgeting Committee artificial intelligence policy universities guidelines 2024 2025; EU AI Act high-risk education higher education guidance`
- **[S33]** [Israel's hottest degrees: medicine leads demand as AI expands, computer science declines](https://www.ynetnews.com/health_science/article/hklarqojgl)  
  שאילתה: `Israel Council for Higher Education CHE Planning and Budgeting Committee artificial intelligence policy universities guidelines 2024 2025; EU AI Act high-risk education higher education guidance`
- **[S32]** [National Program for Artificial Intelligence Program and Snapshot](https://innovationisrael.org.il/wp-content/uploads/2025/05/AI-National-Program-en-14.5.25.pdf)  
  שאילתה: `Israel Council for Higher Education CHE Planning and Budgeting Committee artificial intelligence policy universities guidelines 2024 2025; EU AI Act high-risk education higher education guidance`
- **[S31]** [ISRAEL’S NATIONAL AI PLAN - ACTION PLAN](https://govextra.gov.il/media/cgwme4z1/israel-national-ai-strategic-plan_en.pdf)  
  שאילתה: `Israel Council for Higher Education CHE Planning and Budgeting Committee artificial intelligence policy universities guidelines 2024 2025; EU AI Act high-risk education higher education guidance`
- **[S45]** [EU AI Act High-Risk Obligations for Education](https://trussed.ai/resources/eu-ai-act-high-risk-obligations-for-education)  
  שאילתה: `Israel Council for Higher Education CHE Planning and Budgeting Committee artificial intelligence policy universities guidelines 2024 2025; EU AI Act high-risk education higher education guidance`
- **[S40]** [Frontiers](https://www.frontiersin.org/journals/education/articles/10.3389/feduc.2026.2015408/full)  
  שאילתה: `Israel Council for Higher Education CHE Planning and Budgeting Committee artificial intelligence policy universities guidelines 2024 2025; EU AI Act high-risk education higher education guidance`
- **[S49]** [EU AI Act Duties for Universities Depend on System Use](https://scienmag.com/eu-ai-act-duties-for-universities-depend-on-system-use/)  
  שאילתה: `Israel Council for Higher Education CHE Planning and Budgeting Committee artificial intelligence policy universities guidelines 2024 2025; EU AI Act high-risk education higher education guidance`
- **[S48]** [Education & EdTech — EU AI Act Compliance](https://www.regulation-ai.eu/en/sectors/education/)  
  שאילתה: `Israel Council for Higher Education CHE Planning and Budgeting Committee artificial intelligence policy universities guidelines 2024 2025; EU AI Act high-risk education higher education guidance`
- **[S42]** [EU AI Act Education Rules for Schools and Universities](https://vdf.ai/blog/eu-ai-act-education/)  
  שאילתה: `Israel Council for Higher Education CHE Planning and Budgeting Committee artificial intelligence policy universities guidelines 2024 2025; EU AI Act high-risk education higher education guidance`
- **[S44]** [How to Build a Higher Education AI Policy in 2026](https://mithraai.io/higher-education-ai-policy/)  
  שאילתה: `Israel Council for Higher Education CHE Planning and Budgeting Committee artificial intelligence policy universities guidelines 2024 2025; EU AI Act high-risk education higher education guidance`
- **[S91]** [(PDF) AI tutoring outperforms in-class active learning: an RCT introducing a novel research-based design in an authentic educational setting](https://www.researchgate.net/publication/392839220_AI_tutoring_outperforms_in-class_active_learning_an_RCT_introducing_a_novel_research-based_design_in_an_authentic_educational_setting)  
  שאילתה: `commercial AI tutoring product vs university-developed pilot evaluation higher education learning gains`
- **[S82]** [AI tutoring outperforms in-class active learning: an RCT introducing a novel research-based design in an authentic educational setting](https://www.nature.com/articles/s41598-025-97652-6)  
  שאילתה: `commercial AI tutoring product vs university-developed pilot evaluation higher education learning gains`
- **[S87]** [AI tutoring outperforms in-class active learning: an RCT introducing a novel](https://atelierdesfuturs.org/wp-content/uploads/2025/11/AI-tutoring-outperforms-in-class-active-learning.pdf)  
  שאילתה: `commercial AI tutoring product vs university-developed pilot evaluation higher education learning gains`
- **[S59]** [Do AI Tutors Work? What the Controlled Studies Show](https://lumination.ai/do-ai-tutors-work/)  
  שאילתה: `university pilot generative AI tutor student retention pass rates evaluation results`
- **[S65]** [A Large AI Tutor Trial Found Lower Grades. The Deployment Design Is the Lesson.](https://penciledinplc.com/briefings/ai-tutor-trial-learning-safeguards-2026)  
  שאילתה: `university pilot generative AI tutor student retention pass rates evaluation results`
- **[S25]** [Teaching with AI: A Systematic Review of Chatbots, Generative Tools, and Tutoring Systems in Programming Education](https://arxiv.org/html/2510.03884v1)  
  שאילתה: `AI agents in higher education types teaching assistant tutoring assessment feedback administrative 2024 2025 review universities colleges`