"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import {
  ArrowUpRight,
  BarChart3,
  Bell,
  BookOpen,
  CalendarDays,
  CheckCircle2,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Clock3,
  FileText,
  LayoutGrid,
  Lightbulb,
  Plus,
  Search,
  Sparkles,
  Target,
  TrendingUp,
  Users,
} from "lucide-react";
import { SessionPanel } from "../features/session/SessionPanel";

type CourseCategory = "Маркетинг" | "Аналитика" | "Дизайн" | "Разработка";
type AppView = "courses" | "materials" | "calendar" | "analytics";

type Course = {
  id?: string;
  title: string;
  category: CourseCategory;
  lessons: number;
  duration: string;
  price: string;
  image: string;
  scheduledDate?: string | null;
  sessionsCount?: number;
};

const categoryList: CourseCategory[] = ["Маркетинг", "Аналитика", "Дизайн", "Разработка"];

const courses: Course[] = [
  { title: "Цифровой маркетинг", category: "Маркетинг", lessons: 22, duration: "25 ч", price: "26 400", scheduledDate: "2026-12-16", image: "https://images.unsplash.com/photo-1556761175-b413da4baf72?auto=format&fit=crop&w=900&q=85" },
  { title: "Наука о данных", category: "Аналитика", lessons: 18, duration: "25 ч", price: "32 000", scheduledDate: "2026-12-18", image: "https://images.unsplash.com/photo-1552664730-d307ca884978?auto=format&fit=crop&w=900&q=85" },
  { title: "UI/UX дизайн", category: "Дизайн", lessons: 17, duration: "23 ч", price: "48 800", scheduledDate: "2026-12-22", image: "https://images.unsplash.com/photo-1558655146-d09347e92766?auto=format&fit=crop&w=900&q=85" },
  { title: "Структуры данных", category: "Разработка", lessons: 18, duration: "25 ч", price: "54 000", scheduledDate: "2027-01-05", image: "https://images.unsplash.com/photo-1516321318423-f06f85e504b3?auto=format&fit=crop&w=900&q=85" },
];

const cheatSheets = [
  { id: "marketing-funnel", courseTitle: "Цифровой маркетинг", category: "Маркетинг" as CourseCategory, title: "Воронка продаж за 10 минут", summary: "Основные этапы, метрики и вопросы для быстрой проверки кампании.", bullets: ["Охват → интерес → решение → действие", "CAC и LTV: что сравнивать", "UTM-метки для каждой кампании"], accent: "peach" },
  { id: "data-analysis", courseTitle: "Наука о данных", category: "Аналитика" as CourseCategory, title: "Статистика без лишних формул", summary: "Шпаргалка для чтения данных, графиков и результатов экспериментов.", bullets: ["Среднее, медиана и выбросы", "Корреляция не равна причинности", "Проверяйте размер выборки"], accent: "blue" },
  { id: "design-system", courseTitle: "UI/UX дизайн", category: "Дизайн" as CourseCategory, title: "Основы хорошего интерфейса", summary: "Короткий чек-лист перед тем, как отдавать макет в разработку.", bullets: ["Один главный сценарий на экран", "Контраст и размер текста", "Состояния: hover, loading, error"], accent: "lavender" },
  { id: "algorithms", courseTitle: "Структуры данных", category: "Разработка" as CourseCategory, title: "Алгоритмы: что держать в голове", summary: "Быстрый выбор структуры данных и оценка сложности решения.", bullets: ["Массив — быстрый доступ по индексу", "Стек — последний вошёл, первый вышел", "Оценивайте время и память"], accent: "mint" },
];

function formatDate(value: string, options: Intl.DateTimeFormatOptions = { day: "numeric", month: "long" }) {
  return new Intl.DateTimeFormat("ru-RU", options).format(new Date(`${value}T12:00:00`));
}

function formatWeekday(value: string) {
  return new Intl.DateTimeFormat("ru-RU", { weekday: "short" }).format(new Date(`${value}T12:00:00`)).replace(".", "");
}

function courseImage(category: CourseCategory) {
  return courses.find((course) => course.category === category)?.image ?? courses[0].image;
}

function CourseCard({ course, onOpen }: { course: Course; onOpen: (course: Course) => void }) {
  return <article className="course-card"><button className="course-image" onClick={() => onOpen(course)} aria-label={`Открыть ${course.title}`}><img src={course.image} alt="" /><span className="course-category">{course.category}</span></button><div className="course-body"><h3>{course.title}</h3><div className="course-meta"><span><Users size={14} /> 1.2k</span><span><Clock3 size={14} /> {course.duration}</span></div><div className="course-schedule"><CalendarDays size={14} />{course.scheduledDate ? `Старт: ${formatDate(course.scheduledDate, { day: "numeric", month: "short" })}` : "Бессрочный курс"}</div><div className="course-footer"><strong>{course.price} ₽</strong><button onClick={() => onOpen(course)} aria-label={`Начать курс ${course.title}`}><ArrowUpRight size={18} /></button></div></div></article>;
}

function CalendarView({
  courses: catalog,
  activeCourseKey,
  onOpen,
  onAddCourse,
}: {
  courses: Course[];
  activeCourseKey: string | null;
  onOpen: (course: Course) => void;
  onAddCourse: () => void;
}) {
  const [displayMonth, setDisplayMonth] = useState(() => {
    const now = new Date();
    return new Date(now.getFullYear(), now.getMonth(), 1);
  });
  const scheduledCourses = catalog
    .filter((course): course is Course & { scheduledDate: string } => Boolean(course.scheduledDate))
    .sort((a, b) => a.scheduledDate.localeCompare(b.scheduledDate));
  const monthKey = `${displayMonth.getFullYear()}-${String(displayMonth.getMonth() + 1).padStart(2, "0")}`;
  const monthCourses = scheduledCourses.filter((course) => course.scheduledDate.startsWith(monthKey));
  const currentCourse = catalog.find((course) => (course.id ?? course.title) === activeCourseKey);
  const categoryStats = categoryList.map((category) => ({
    category,
    count: catalog.filter((course) => course.category === category).length,
  }));
  const maxCategoryCount = Math.max(...categoryStats.map((item) => item.count), 1);
  const popularCourses = [...catalog]
    .filter((course) => (course.sessionsCount ?? 0) > 0)
    .sort((a, b) => (b.sessionsCount ?? 0) - (a.sessionsCount ?? 0))
    .slice(0, 3);

  function changeMonth(offset: number) {
    setDisplayMonth((current) => new Date(current.getFullYear(), current.getMonth() + offset, 1));
  }

  return (
    <div className="dashboard page-dashboard">
      <section className="page-heading">
        <div>
          <span className="eyebrow">План обучения</span>
          <h1>Календарь</h1>
          <p>Все запланированные занятия и ориентиры на ближайшие недели.</p>
        </div>
        <button className="primary-button" onClick={onAddCourse}>
          <Plus size={17} /> Добавить курс
        </button>
      </section>
      <div className="calendar-layout">
        <section className="calendar-main panel-card">
          <div className="calendar-title-row">
            <div>
              <span className="eyebrow">
                {formatDate(
                  `${displayMonth.getFullYear()}-${String(displayMonth.getMonth() + 1).padStart(2, "0")}-01`,
                  { month: "long", year: "numeric" },
                )}
              </span>
              <h2>Ваш учебный график</h2>
            </div>
            <div className="calendar-controls">
              <button aria-label="Предыдущий месяц" onClick={() => changeMonth(-1)}>
                <ChevronLeft size={17} />
              </button>
              <button aria-label="Следующий месяц" onClick={() => changeMonth(1)}>
                <ChevronRight size={17} />
              </button>
            </div>
          </div>
          <div className="calendar-week-strip">
            {monthCourses.map((course) => (
              <button className="calendar-day" key={course.id || course.title} onClick={() => onOpen(course)}>
                <span>{formatWeekday(course.scheduledDate)}</span>
                <strong>{formatDate(course.scheduledDate, { day: "numeric" })}</strong>
                <small>{formatDate(course.scheduledDate, { month: "short" })}</small>
                <i className={`calendar-dot ${course.category === "Разработка" ? "cyan" : course.category === "Дизайн" ? "lavender-dot" : "navy"}`} />
              </button>
            ))}
          </div>
          <div className="agenda-heading">
            <h3>Запланированные курсы</h3>
            <span>{monthCourses.length} курсов</span>
          </div>
          <div className="agenda-list">
            {monthCourses.length ? monthCourses.map((course) => (
              <button className="agenda-row" key={`agenda-${course.id || course.title}`} onClick={() => onOpen(course)}>
                <span className="agenda-date">
                  <strong>{formatDate(course.scheduledDate, { day: "2-digit" })}</strong>
                  <small>{formatDate(course.scheduledDate, { month: "short" })}</small>
                </span>
                <span className="agenda-course">
                  <strong>{course.title}</strong>
                  <small>{course.category} · {course.lessons} занятий · {course.duration}</small>
                </span>
                <span className="agenda-status">Запланировано <ArrowUpRight size={15} /></span>
              </button>
            )) : <div className="empty-state"><CalendarDays size={22} /><p>В этом месяце нет курсов с датой.</p></div>}
          </div>
        </section>
        <aside className="calendar-sidebar">
          <section className="metric-card current-course-card">
            <div className="metric-heading"><span>Сейчас вы проходите</span><Target size={17} /></div>
            {currentCourse ? (
              <button className="current-course-link" onClick={() => onOpen(currentCourse)}>
                <span className="current-course-image"><img src={currentCourse.image} alt="" /></span>
                <span><strong>{currentCourse.title}</strong><small>{currentCourse.category}</small></span>
                <ArrowUpRight size={16} />
              </button>
            ) : <div className="metric-empty">Откройте курс, чтобы он появился здесь.</div>}
          </section>
          <section className="metric-card">
            <div className="metric-heading"><span>Популярные курсы</span><TrendingUp size={17} /></div>
            <div className="popular-list">
              {popularCourses.length ? popularCourses.map((course, index) => (
                <button className="popular-metric-row" key={course.id || course.title} onClick={() => onOpen(course)}>
                  <span className="popular-rank">0{index + 1}</span>
                  <span><strong>{course.title}</strong><small>{course.sessionsCount ?? 0} запусков</small></span>
                  <ArrowUpRight size={15} />
                </button>
              )) : <div className="metric-empty">Рейтинг появится после первых запусков курсов.</div>}
            </div>
          </section>
          <section className="metric-card category-metric-card">
            <div className="metric-heading"><span>Курсы по категориям</span><BarChart3 size={17} /></div>
            <div className="category-bars">
              {categoryStats.map((item) => (
                <div className="category-bar-row" key={item.category}>
                  <div><span>{item.category}</span><strong>{item.count}</strong></div>
                  <div className="category-bar-track"><i style={{ width: `${(item.count / maxCategoryCount) * 100}%` }} /></div>
                </div>
              ))}
            </div>
          </section>
        </aside>
      </div>
    </div>
  );
}

function MaterialsView({ courses: catalog, onOpen }: { courses: Course[]; onOpen: (course: Course) => void }) {
  const availableSheets = cheatSheets.flatMap((sheet) => {
    const course = catalog.find((item) => item.title === sheet.courseTitle);
    return course ? [{ ...sheet, course }] : [];
  });

  return (
    <div className="dashboard page-dashboard">
      <section className="page-heading">
        <div>
          <span className="eyebrow">База знаний</span>
          <h1>Материалы</h1>
          <p>Короткие шпаргалки, чтобы быстро освежить главное из ваших курсов.</p>
        </div>
        <div className="materials-total"><FileText size={18} /><strong>{availableSheets.length}</strong><span>шпаргалки</span></div>
      </section>
      <section className="materials-intro panel-card">
        <div className="materials-intro-icon"><Lightbulb size={24} /></div>
        <div><h2>Самое важное — под рукой</h2><p>Сохраняйте ключевые идеи и возвращайтесь к ним перед занятием или рабочей задачей.</p></div>
        <Sparkles size={22} />
      </section>
      <section className="materials-grid">
        {availableSheets.length ? availableSheets.map((sheet) => (
          <article className={`cheat-card ${sheet.accent}`} key={sheet.id}>
            <div className="cheat-card-top"><span className="cheat-category">{sheet.category}</span><FileText size={19} /></div>
            <div className="cheat-visual"><img src={sheet.course.image} alt="" /></div>
            <h2>{sheet.title}</h2>
            <p>{sheet.summary}</p>
            <ul>{sheet.bullets.map((bullet) => <li key={bullet}><CheckCircle2 size={15} />{bullet}</li>)}</ul>
            <div className="cheat-footer">
              <span><Clock3 size={14} /> 5 мин чтения</span>
              <button onClick={() => onOpen(sheet.course)}>Открыть курс <ArrowUpRight size={15} /></button>
            </div>
          </article>
        )) : <div className="empty-state materials-empty"><FileText size={22} /><p>Для добавленных курсов шпаргалки пока не подготовлены.</p></div>}
      </section>
    </div>
  );
}

function AnalyticsView({ courses: catalog }: { courses: Course[] }) {
  const categoryStats = categoryList.map((category) => ({
    category,
    count: catalog.filter((course) => course.category === category).length,
  }));
  const scheduledCount = catalog.filter((course) => course.scheduledDate).length;
  const evergreenCount = catalog.length - scheduledCount;
  const plannedPercent = catalog.length ? Math.round((scheduledCount / catalog.length) * 100) : 0;
  const maxCategoryCount = Math.max(...categoryStats.map((item) => item.count), 1);

  return (
    <div className="dashboard page-dashboard">
      <section className="page-heading">
        <div><span className="eyebrow">Ваши результаты</span><h1>Аналитика</h1><p>Сводка по учебному каталогу и планированию курсов.</p></div>
      </section>
      <section className="analytics-grid">
        <article className="analytics-hero panel-card">
          <div className="metric-heading"><span>Курсы в каталоге</span><BookOpen size={18} /></div>
          <strong className="analytics-number">{catalog.length}</strong>
          <p>всего курсов</p>
          <div className="analytics-summary-row"><span>С датой</span><strong>{scheduledCount}</strong></div>
          <div className="analytics-summary-row"><span>Бессрочные</span><strong>{evergreenCount}</strong></div>
        </article>
        <article className="analytics-category panel-card">
          <div className="metric-heading"><span>Распределение курсов</span><BarChart3 size={18} /></div>
          {categoryStats.map((item) => (
            <div className="analytics-category-row" key={item.category}>
              <div><span>{item.category}</span><strong>{item.count}</strong></div>
              <div className="category-bar-track"><i style={{ width: `${(item.count / maxCategoryCount) * 100}%` }} /></div>
            </div>
          ))}
        </article>
        <article className="analytics-goal panel-card">
          <div className="metric-heading"><span>Курсы в расписании</span><CalendarDays size={18} /></div>
          <strong className="analytics-number">{scheduledCount} из {catalog.length}</strong>
          <p>курсов имеют дату начала</p>
          <div className="goal-ring" style={{ background: `conic-gradient(#3152d5 0 ${plannedPercent}%, #e8edf9 ${plannedPercent}% 100%)` }}>
            <span>{plannedPercent}%</span>
          </div>
        </article>
      </section>
    </div>
  );
}

export default function HomePage() {
  const [view, setView] = useState<AppView>("courses");
  const [isSessionOpen, setIsSessionOpen] = useState(false);
  const [category, setCategory] = useState("Все курсы");
  const [search, setSearch] = useState("");
  const [selectedCourse, setSelectedCourse] = useState<Course>(courses[0]);
  const [activeCourseKey, setActiveCourseKey] = useState<string | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [backendCourses, setBackendCourses] = useState<Course[]>([]);
  const [newTitle, setNewTitle] = useState("Процедурная генерация рельефа");
  const [newDescription, setNewDescription] = useState("Генерация рельефа по трёхцветному топологическому графу");
  const [newCategory, setNewCategory] = useState<CourseCategory>("Разработка");
  const [newDate, setNewDate] = useState("");
  const [isEvergreen, setIsEvergreen] = useState(true);
  const [createError, setCreateError] = useState("");
  const [courseNotice, setCourseNotice] = useState("");
  const [isCreating, setIsCreating] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    setActiveCourseKey(window.localStorage.getItem("lotsiya-current-course"));
  }, []);

  useEffect(() => {
    fetch("/api/courses").then((response) => response.json()).then((rows: Array<{ id: string; title: string; description: string; category?: CourseCategory; scheduled_date?: string | null; sessions_count?: number }>) => {
      const mapped = rows.map((row) => ({ title: row.title, category: row.category ?? (row.id === "demo-course" ? "Маркетинг" : "Разработка"), lessons: 12, duration: "18 ч", price: "0", image: courseImage(row.category ?? "Разработка"), scheduledDate: row.scheduled_date ?? null, sessionsCount: row.sessions_count ?? 0, id: row.id }));
      setBackendCourses(mapped);
    }).catch(() => setBackendCourses([]));
  }, []);

  async function createCourse() {
    if (isCreating) return;
    if (!newTitle.trim()) { setCreateError("Добавьте название курса"); return; }
    if (!isEvergreen && !newDate) { setCreateError("Выберите дату курса или включите бессрочный формат"); return; }
    setCreateError(""); setIsCreating(true);
    try {
      const response = await fetch("/api/courses", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ title: newTitle, description: newDescription, category: newCategory, scheduled_date: isEvergreen ? null : newDate }) });
      if (!response.ok) throw new Error("Не удалось создать курс");
      const course = await response.json() as { id: string; title: string; description: string; category: CourseCategory; scheduled_date?: string | null; sessions_count?: number };
      setBackendCourses((current) => [{ id: course.id, title: course.title, category: course.category, lessons: 12, duration: "18 ч", price: "0", scheduledDate: course.scheduled_date ?? null, sessionsCount: course.sessions_count ?? 0, image: courseImage(course.category) }, ...current]);
      setCourseNotice(""); const file = fileInputRef.current?.files?.[0]; if (file) await uploadCourseMaterial(course.id, file); if (fileInputRef.current) fileInputRef.current.value = ""; setShowCreate(false);
    } catch (error) { setCreateError(error instanceof Error ? error.message : "Не удалось создать курс"); } finally { setIsCreating(false); }
  }

  async function uploadCourseMaterial(courseId: string, file: File) {
    setCourseNotice("");
    try { const form = new FormData(); form.append("file", file); const response = await fetch(`/api/courses/${courseId}/materials`, { method: "POST", body: form }); const result = await response.json() as { detail?: string; chunks?: number }; if (!response.ok) throw new Error(result.detail ?? "Не удалось загрузить учебный материал"); setCourseNotice(`«${file.name}» загружен и проиндексирован: ${result.chunks ?? 0} фрагментов.`); } catch (error) { setCourseNotice(`Материал не загружен: ${error instanceof Error ? error.message : "неизвестная ошибка"}`); }
  }

  const courseCatalog = backendCourses.length ? backendCourses : courses;
  const filteredCourses = useMemo(() => courseCatalog.filter((course) => (category === "Все курсы" || course.category === category) && course.title.toLowerCase().includes(search.toLowerCase())), [category, search, courseCatalog]);
  function openCourse(course: Course) {
    setSelectedCourse(course);
    const courseKey = course.id ?? course.title;
    setActiveCourseKey(courseKey);
    window.localStorage.setItem("lotsiya-current-course", courseKey);
    setIsSessionOpen(true);
  }
  function navigate(nextView: AppView) { setIsSessionOpen(false); setView(nextView); }
  if (isSessionOpen) return <SessionPanel courseId={selectedCourse.id || "demo-course"} courseTitle={selectedCourse.title} onBack={() => setIsSessionOpen(false)} />;

  const navItems: Array<{ label: string; view: AppView }> = [{ label: "Панель", view: "courses" }, { label: "Курсы", view: "courses" }, { label: "Материалы", view: "materials" }, { label: "Календарь", view: "calendar" }, { label: "Аналитика", view: "analytics" }];
  return <main className="app-shell"><header className="topbar"><button className="brand" aria-label="На главную" onClick={() => navigate("courses")}><img className="brand-logo" src="/lotsiya-logo.png" alt="" /><span>Лоция</span></button><nav className="main-nav" aria-label="Основная навигация">{navItems.map((item) => <button key={item.label} className={(view === item.view && item.label !== "Панель") || (item.label === "Курсы" && view === "courses") ? "active" : ""} onClick={() => navigate(item.view)}>{item.label}</button>)}</nav><div className="topbar-actions"><button className="icon-button" aria-label="Поиск"><Search size={18} /></button><button className="icon-button notification" aria-label="Уведомления"><Bell size={18} /><span /></button><button className="profile-button"><span className="profile-avatar">ЧД</span><span><strong>Чупров Д.</strong><small>Администратор</small></span><ChevronDown size={15} /></button></div></header>
    {view === "courses" && <div className="dashboard"><section className="hero-grid"><article className="learning-hero"><div className="hero-copy"><span className="eyebrow">Продолжите обучение</span><h1>Осваивайте новое каждый день</h1><p>Короткие занятия с двумя ведущими адаптируются под ваш темп и уровень понимания.</p><button className="primary-button" onClick={() => openCourse(courseCatalog[0])}>Продолжить <ArrowUpRight size={17} /></button></div><div className="hero-visual" aria-hidden="true"><div className="hero-orbit orbit-one" /><div className="hero-orbit orbit-two" /><div className="hero-avatar"><img src="/avatars/cat-avatar.png" alt="" /></div></div></article><article className="category-panel"><div className="panel-heading"><h2>Курсы по категориям</h2><button>За неделю <ChevronDown size={13} /></button></div><div className="gauge" aria-label="Всего курсов"><div className="gauge-track" /><div className="gauge-label"><strong>{courseCatalog.length}</strong><span>Всего курсов</span></div></div><div className="category-legend">{categoryList.map((item, index) => <span key={item}><i className={["navy", "sky", "cyan", "ice"][index]} /> {item} {courseCatalog.filter((course) => course.category === item).length}</span>)}</div></article><article className="popular-panel"><div className="panel-heading"><h2>Популярное на этой неделе</h2><button className="icon-button small" aria-label="Другие действия"><LayoutGrid size={16} /></button></div>{courseCatalog.slice(0, 3).map((course) => <button className="popular-row" key={course.id || course.title} onClick={() => openCourse(course)}><span className="popular-icon"><BookOpen size={16} /></span><span className="popular-copy"><strong>{course.title}</strong><small>{course.category}</small></span><ArrowUpRight size={16} /></button>)}</article></section><section className="courses-section"><div className="courses-toolbar"><div><span className="eyebrow">Мой каталог</span><h2>{category}</h2></div><div className="course-tools"><label className="search-box"><Search size={16} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Поиск курсов" /></label><select value={category} onChange={(event) => setCategory(event.target.value)} aria-label="Категория"><option>Все курсы</option>{categoryList.map((item) => <option key={item}>{item}</option>)}</select><button className="primary-icon" aria-label="Добавить курс" onClick={() => setShowCreate(true)}><Plus size={19} /></button></div></div>{courseNotice && <p className="course-notice" role="alert">{courseNotice}</p>}<div className="course-grid">{filteredCourses.map((course) => <CourseCard key={course.id || course.title} course={course} onOpen={openCourse} />)}</div><div className="carousel-controls"><button aria-label="Предыдущие курсы"><ChevronLeft size={18} /></button><button className="selected" aria-label="Следующие курсы"><ChevronRight size={18} /></button></div></section></div>}
    {view === "calendar" && <CalendarView courses={courseCatalog} activeCourseKey={activeCourseKey} onOpen={openCourse} onAddCourse={() => setShowCreate(true)} />}{view === "materials" && <MaterialsView courses={courseCatalog} onOpen={openCourse} />}{view === "analytics" && <AnalyticsView courses={courseCatalog} />}
    {showCreate && <div className="modal-backdrop" role="presentation" onMouseDown={() => !isCreating && setShowCreate(false)}><section className="create-modal" role="dialog" aria-modal="true" aria-label="Создание курса" onMouseDown={(event) => event.stopPropagation()}><span className="eyebrow">Новый курс</span><h2>Добавить курс</h2><label>Название<input value={newTitle} onChange={(event) => setNewTitle(event.target.value)} /></label><label>Описание<textarea value={newDescription} onChange={(event) => setNewDescription(event.target.value)} /></label><label>Категория<select value={newCategory} onChange={(event) => setNewCategory(event.target.value as CourseCategory)}>{categoryList.map((item) => <option key={item}>{item}</option>)}</select></label><fieldset className="schedule-fieldset"><legend>Дата курса</legend><label className="evergreen-option"><input type="checkbox" checked={isEvergreen} onChange={(event) => setIsEvergreen(event.target.checked)} /><span><strong>Бессрочный курс</strong><small>Без даты окончания и дедлайна</small></span></label>{!isEvergreen && <label>Дата начала<input type="date" value={newDate} onChange={(event) => setNewDate(event.target.value)} /></label>}</fieldset><label>Учебный материал<input ref={fileInputRef} type="file" accept=".docx,.pdf,.txt,.md" /></label>{createError && <p className="form-error" role="alert">{createError}</p>}<div className="modal-actions"><button disabled={isCreating} onClick={() => setShowCreate(false)}>Отмена</button><button className="primary-button" disabled={isCreating} onClick={createCourse}>{isCreating ? "Создание…" : "Создать курс"}</button></div></section></div>}
  </main>;
}
