import { useState, type FormEvent } from "react";

import {
  employmentOptions,
  gradeOptions,
  loadSearchSettings,
  saveSearchSettings,
  type SearchSettings,
  type SearchSettingsDraft,
} from "../data/search-settings";

const skillOptions = [
  "Python", "SQL", "JavaScript", "Git", "React", "TypeScript", "Docker",
  "PostgreSQL", "Java", "HTML", "CSS", "Linux", "Go", "C++", "C#",
  "Node.js", "FastAPI", "Django", "Kubernetes", "Тестирование", "QA",
  "Figma", "Анализ данных", "Excel", "Postman", "REST API",
];

const locations: Record<string, readonly string[]> = {
  "Россия": ["Москва", "Санкт-Петербург", "Новосибирск", "Екатеринбург", "Казань", "Нижний Новгород", "Томск", "Краснодар", "Самара", "Уфа"],
  "Казахстан": ["Алматы", "Астана", "Шымкент", "Караганда"],
  "Беларусь": ["Минск", "Брест", "Гомель", "Гродно", "Витебск"],
  "Армения": ["Ереван", "Гюмри"],
  "Грузия": ["Тбилиси", "Батуми", "Кутаиси"],
  "Узбекистан": ["Ташкент", "Самарканд"],
  "Кыргызстан": ["Бишкек", "Ош"],
};

function toDraft(settings: SearchSettings): SearchSettingsDraft {
  return {...settings, skills: settings.skills.join(", "), salaryMin: settings.salaryMin?.toString() ?? ""};
}

export function SearchSettingsForm() {
  const [draft, setDraft] = useState(() => toDraft(loadSearchSettings()));
  const [saved, setSaved] = useState(false);
  const [skillQuery, setSkillQuery] = useState("");
  const selectedSkills = draft.skills.split(",").map((skill) => skill.trim()).filter(Boolean);
  const suggestedSkills = skillOptions.filter((skill) =>
    skill.toLowerCase().includes(skillQuery.trim().toLowerCase()) &&
    !selectedSkills.some((selected) => selected.toLowerCase() === skill.toLowerCase()),
  ).slice(0, 8);

  function updateDraft<Field extends keyof SearchSettingsDraft>(field: Field, value: SearchSettingsDraft[Field]) {
    setDraft((current) => ({ ...current, [field]: value }));
    setSaved(false);
  }

  function handleSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setDraft(toDraft(saveSearchSettings(draft)));
    setSaved(true);
  }

  return (
    <form className="profile-card" aria-labelledby="settings-heading" onSubmit={handleSave}>
      <h2 id="settings-heading">Настройки поиска</h2>
      <div className="settings-fields">
        <label className="settings-field">
          <span>Грейд</span>
          <select
            name="grade"
            value={draft.grade}
            onChange={(event) => updateDraft("grade", event.target.value)}
          >
            <option value="">Любой грейд</option>
            {gradeOptions.map(({ value, label }) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
        </label>
        <label className="settings-field">
          <span>Страна</span>
          <input
            name="country"
            list="country-options"
            placeholder="Например, Россия"
            value={draft.country}
            onChange={(event) => {
              const country = event.target.value;
              setDraft((current) => ({...current, country, city: country === current.country ? current.city : ""}));
              setSaved(false);
            }}
          />
          <datalist id="country-options">
            {Object.keys(locations).map((country) => <option key={country} value={country} />)}
          </datalist>
        </label>
        <label className="settings-field">
          <span>Город</span>
          <input
            name="city"
            list="city-options"
            placeholder="Например, Новосибирск"
            value={draft.city}
            onChange={(event) => updateDraft("city", event.target.value)}
          />
          <datalist id="city-options">
            {(Object.entries(locations).find(([country]) => country.toLowerCase() === draft.country.trim().toLowerCase())?.[1] ?? [])
              .map((city) => <option key={city} value={city} />)}
          </datalist>
        </label>
        <label className="settings-field">
          <span>Зарплата от, ₽ в месяц</span>
          <input
            type="number"
            inputMode="numeric"
            min="0"
            max={Number.MAX_SAFE_INTEGER}
            step="1"
            name="salaryMin"
            placeholder="Например, 90000"
            value={draft.salaryMin}
            onChange={(event) => updateDraft("salaryMin", event.target.value)}
          />
        </label>
      </div>
      <div className="settings-field">
        <label htmlFor="skill-search">Навыки</label>
        <input
          id="skill-search"
          placeholder="Найти навык"
          value={skillQuery}
          onChange={(event) => setSkillQuery(event.target.value)}
        />
        <div className="skill-list" aria-label="Выбранные навыки">
          {selectedSkills.map((skill) => (
            <button type="button" className="skill-chip selected" key={skill}
              onClick={() => updateDraft("skills", selectedSkills.filter((item) => item !== skill).join(", "))}
              aria-label={`Удалить ${skill}`}>
              {skill} ×
            </button>
          ))}
        </div>
        <span>{skillQuery ? "Результаты поиска" : "Популярные навыки"}</span>
        <div className="skill-list">
          {suggestedSkills.map((skill) => (
            <button type="button" className="skill-chip" key={skill}
              onClick={() => {
                updateDraft("skills", [...selectedSkills, skill].join(", "));
                setSkillQuery("");
              }}>
              + {skill}
            </button>
          ))}
          {suggestedSkills.length === 0 && <span>Навыки не найдены</span>}
        </div>
      </div>
      <fieldset className="settings-formats">
        <legend>Формат работы</legend>
        <div>
          {employmentOptions.map(({value, label}) => (
            <label key={value}>
              <input
                type="checkbox"
                name="employmentTypes"
                value={value}
                checked={draft.employmentTypes.includes(value)}
                onChange={(event) => updateDraft("employmentTypes", event.target.checked
                  ? [...draft.employmentTypes, value]
                  : draft.employmentTypes.filter((format) => format !== value))}
              />
              {label}
            </label>
          ))}
        </div>
      </fieldset>
      <div className="settings-actions">
        <button type="submit" className="button button-secondary">Сохранить настройки</button>
        <p className="profile-note" role="status">{saved ? "Настройки сохранены" : ""}</p>
      </div>
    </form>
  );
}
