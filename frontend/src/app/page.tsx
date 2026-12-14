"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import {
  ArrowUpRight,
  Bell,
  BookOpen,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Clock3,
  LayoutGrid,
  Plus,
  Search,
  Users,
} from "lucide-react";
import { SessionPanel } from "../features/session/SessionPanel";

const courses = [
  { title: "Цифровой маркетинг", category: "Маркетинг", lessons: 22, duration: "25 ч", price: "26 400", image: "https://images.unsplash.com/photo-1556761175-b413da4baf72?auto=format&fit=crop&w=900&q=85" },
  { title: "Наука о данных", category: "Аналитика", lessons: 18, duration: "25 ч", price: "32 000", image: "https://images.unsplash.com/photo-1552664730-d307ca884978?auto=format&fit=crop&w=900&q=85" },
  { title: "UI/UX дизайн", category: "Дизайн", lessons: 17, duration: "23 ч", price: "48 800", image: "https://images.unsplash.com/photo-1558655146-d09347e92766?auto=format&fit=crop&w=900&q=85" },
  { title: "Структуры данных", category: "Разработка", lessons: 18, duration: "25 ч", price: "54 000", image: "https://images.unsplash.com/photo-1516321318423-f06f85e504b3?auto=format&fit=crop&w=900&q=85" },
];

type CourseCategory = "Маркетинг" | "Аналитика" | "Дизайн" | "Разработка";
type Course = (typeof courses)[number] & { id?: string };

export default function HomePage() {
  const [view, setView] = useState<"courses" | "session">("courses");
  const [category, setCategory] = useState("Все курсы");
  const [search, setSearch] = useState("");
  const [selectedCourse, setSelectedCourse] = useState<Course>(courses[0]);
  const [showCreate, setShowCreate] = useState(false);
  const [backendCourses, setBackendCourses] = useState<Course[]>([]);
  const [newTitle, setNewTitle] = useState("Процедурная генерация рельефа");
  const [newDescription, setNewDescription] = useState("Генерация рельефа по трёхцветному топологическому графу");
  const [newCategory, setNewCategory] = useState<CourseCategory>("Разработка");
  const [createError, setCreateError] = useState("");
  const [courseNotice, setCourseNotice] = useState("");
  const [isCreating, setIsCreating] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    fetch("/api/courses")
      .then((response) => response.json())
      .then((rows: Array<{ id: string; title: string; description: string; category?: CourseCategory }>) => {
        const mapped = rows.map((row) => ({
          title: row.title,
          category: row.category ?? (row.id === "demo-course" ? "Маркетинг" : "Разработка"),
          lessons: 12,
          duration: "18 ч",
          price: "0",
          image: "https://images.unsplash.com/photo-1533134486753-c833f0ed4866?auto=format&fit=crop&w=900&q=85",
          id: row.id,
        }));
        setBackendCourses(mapped.sort((a, b) => a.title === "Процедурная генерация рельефа" ? -1 : 1));
      })
      .catch(() => setBackendCourses([]));
  }, []);

  async function createCourse() {
    if (isCreating) return;
    setCreateError("");
    setIsCreating(true);
    try {
      const response = await fetch("/api/courses", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title: newTitle, description: newDescription, category: newCategory }),
      });
      if (!response.ok) throw new Error("Не удалось создать курс");
      const course = await response.json() as { id: string; title: string; description: string; category: CourseCategory };
      setBackendCourses((current) => [{
        id: course.id,
        title: course.title,
        category: course.category,
        lessons: 12,
        duration: "18 ч",
        price: "0",
        image: "https://images.unsplash.com/photo-1533134486753-c833f0ed4866?auto=format&fit=crop&w=900&q=85",
      }, ...current]);
      setCourseNotice("");
      const file = fileInputRef.current?.files?.[0];
      if (file) {
        await uploadCourseMaterial(course.id, file);
      }
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
      setShowCreate(false);
    } catch (error) {
      setCreateError(error instanceof Error ? error.message : "Не удалось создать курс");
    } finally {
      setIsCreating(false);
    }
  }

  async function uploadCourseMaterial(courseId: string, file: File) {
    setCourseNotice("");
    try {
      const form = new FormData();
      form.append("file", file);
      const response = await fetch(`/api/courses/${courseId}/materials`, {
        method: "POST",
        body: form,
      });
      const result = await response.json() as { detail?: string; chunks?: number };
      if (!response.ok) {
        throw new Error(result.detail ?? "Не удалось загрузить учебный материал");
      }
      setCourseNotice(`«${file.name}» загружен и проиндексирован: ${result.chunks ?? 0} фрагментов.`);
    } catch (error) {
      const detail = error instanceof Error ? error.message : "Не удалось загрузить учебный материал";
      setCourseNotice(`Материал не загружен: ${detail}`);
    }
  }

  const courseCatalog: Course[] = backendCourses.length ? backendCourses : courses;

  const filteredCourses = useMemo(() => courseCatalog.filter((course) => {
    const matchesCategory = category === "Все курсы" || course.category === category;
    const matchesSearch = course.title.toLowerCase().includes(search.toLowerCase());
    return matchesCategory && matchesSearch;
  }), [category, search, courseCatalog]);

  function openCourse(course: Course) {
    setSelectedCourse(course);
    setView("session");
  }

  if (view === "session") {
    return <SessionPanel courseId={selectedCourse.id || "demo-course"} courseTitle={selectedCourse.title} onBack={() => setView("courses")} />;
  }

  return (
    <main className="app-shell">
      <header className="topbar">
        <button className="brand" aria-label="На главную">
          <img className="brand-logo" src="/lotsiya-logo.png" alt="" />
          <span>Лоция</span>
        </button>

        <nav className="main-nav" aria-label="Основная навигация">
          {["Панель", "Курсы", "Материалы", "Календарь", "Аналитика"].map((item, index) => (
            <button key={item} className={index === 1 ? "active" : ""}>{item}</button>
          ))}
        </nav>

        <div className="topbar-actions">
          <button className="icon-button" aria-label="Поиск"><Search size={18} /></button>
          <button className="icon-button notification" aria-label="Уведомления"><Bell size={18} /><span /></button>
          <button className="profile-button">
            <span className="profile-avatar">ЛС</span>
            <span><strong>Линкольн С.</strong><small>Администратор</small></span>
            <ChevronDown size={15} />
          </button>
        </div>
      </header>

      <div className="dashboard">
        <section className="hero-grid">
          <article className="learning-hero">
            <div className="hero-copy">
              <span className="eyebrow">Продолжите обучение</span>
              <h1>Осваивайте новое каждый день</h1>
              <p>Короткие занятия с двумя ведущими адаптируются под ваш темп и уровень понимания.</p>
              <button className="primary-button" onClick={() => openCourse(courseCatalog[0])}>
                Продолжить <ArrowUpRight size={17} />
              </button>
            </div>
            <div className="hero-visual" aria-hidden="true">
              <div className="hero-orbit orbit-one" />
              <div className="hero-orbit orbit-two" />
              <div className="hero-avatar">
                <img src="/avatars/cat-avatar.png" alt="" />
              </div>
            </div>
          </article>

          <article className="category-panel">
            <div className="panel-heading">
              <h2>Курсы по категориям</h2>
              <button>За неделю <ChevronDown size={13} /></button>
            </div>
            <div className="gauge" aria-label="Всего 350 курсов">
              <div className="gauge-track" />
              <div className="gauge-label"><strong>350</strong><span>Всего курсов</span></div>
            </div>
            <div className="category-legend">
              <span><i className="navy" /> Дизайн 60</span>
              <span><i className="sky" /> Маркетинг 70</span>
              <span><i className="cyan" /> Разработка 80</span>
              <span><i className="ice" /> Аналитика 70</span>
            </div>
          </article>

          <article className="popular-panel">
            <div className="panel-heading">
              <h2>Популярное на этой неделе</h2>
              <button className="icon-button small" aria-label="Другие действия"><LayoutGrid size={16} /></button>
            </div>
            {courseCatalog.slice(0, 3).map((course) => (
              <button className="popular-row" key={course.id || course.title} onClick={() => openCourse(course)}>
                <span className="popular-icon"><BookOpen size={16} /></span>
                <span className="popular-copy"><strong>{course.title}</strong><small>{course.category}</small></span>
                <ArrowUpRight size={16} />
              </button>
            ))}
          </article>
        </section>

        <section className="courses-section">
          <div className="courses-toolbar">
            <div>
              <span className="eyebrow">Мой каталог</span>
              <h2>{category}</h2>
            </div>
            <div className="course-tools">
              <label className="search-box">
                <Search size={16} />
                <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Поиск курсов" />
              </label>
              <select value={category} onChange={(event) => setCategory(event.target.value)} aria-label="Категория">
                <option>Все курсы</option>
                <option>Маркетинг</option>
                <option>Аналитика</option>
                <option>Дизайн</option>
                <option>Разработка</option>
              </select>
              <button className="primary-icon" aria-label="Добавить курс" onClick={() => setShowCreate(true)}><Plus size={19} /></button>
            </div>
          </div>

          {courseNotice && <p className="course-notice" role="alert">{courseNotice}</p>}
          <div className="course-grid">
            {filteredCourses.map((course) => (
              <article className="course-card" key={course.id || course.title}>
                <button className="course-image" onClick={() => openCourse(course)} aria-label={`Открыть ${course.title}`}>
                  <img src={course.image} alt="" />
                  <span className="course-category">{course.category}</span>
                </button>
                <div className="course-body">
                  <h3>{course.title}</h3>
                  <div className="course-meta"><span><Users size={14} /> 1.2k</span><span><Clock3 size={14} /> {course.duration}</span></div>
                  <div className="course-footer">
                    <strong>{course.price} ₽</strong>
                    <button onClick={() => openCourse(course)} aria-label={`Начать курс ${course.title}`}><ArrowUpRight size={18} /></button>
                  </div>
                </div>
              </article>
            ))}
          </div>
          <div className="carousel-controls">
            <button aria-label="Предыдущие курсы"><ChevronLeft size={18} /></button>
            <button className="selected" aria-label="Следующие курсы"><ChevronRight size={18} /></button>
          </div>
        </section>
      </div>
      {showCreate && (
        <div className="modal-backdrop" role="presentation" onMouseDown={() => !isCreating && setShowCreate(false)}>
          <section className="create-modal" role="dialog" aria-modal="true" aria-label="Создание курса" onMouseDown={(event) => event.stopPropagation()}>
            <span className="eyebrow">Новый курс</span>
            <h2>Добавить курс</h2>
            <label>Название<input value={newTitle} onChange={(event) => setNewTitle(event.target.value)} /></label>
            <label>Описание<textarea value={newDescription} onChange={(event) => setNewDescription(event.target.value)} /></label>
            <label>Категория
              <select value={newCategory} onChange={(event) => setNewCategory(event.target.value as CourseCategory)}>
                <option>Маркетинг</option>
                <option>Аналитика</option>
                <option>Дизайн</option>
                <option>Разработка</option>
              </select>
            </label>
            <label>Учебный материал<input ref={fileInputRef} type="file" accept=".docx,.pdf,.txt,.md" /></label>
            {createError && <p role="alert">{createError}</p>}
            <div className="modal-actions"><button disabled={isCreating} onClick={() => setShowCreate(false)}>Отмена</button><button className="primary-button" disabled={isCreating} onClick={createCourse}>{isCreating ? "Создание…" : "Создать курс"}</button></div>
          </section>
        </div>
      )}
    </main>
  );
}
