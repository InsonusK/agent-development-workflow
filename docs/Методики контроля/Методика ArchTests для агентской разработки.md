# Методика ArchTests для агентской разработки

## 1. Что такое архитектурные тесты (ArchTests)

Архитектурные тесты (**ArchTests**) — это автоматизированные проверки, которые описывают и контролируют архитектурные границы, правила зависимостей, соглашения об именовании и структуру модулей в виде исполняемого кода.

В контексте **агентской разработки** (когда код пишут и модифицируют ИИ-агенты):

- **Детерминированные границы вместо длинных промптов:** архитектурные ограничения проверяются автоматически в CI/CD и локальных циклах агента.
- **Быстрая обратная связь:** при нарушении слоя (например, доменный слой начинает импортировать адаптер БД) тест падает сразу и выдаёт точное сообщение об ошибке, которое агент использует для самоисправления.
- **Предотвращение архитектурной деградации:** по мере роста числа задач и параллельных изменений кодовая база сохраняет заданную структуру (Clean Architecture, Hexagonal, DDD, модульный монолит).

## 2. Основные категории правил

1. **Правила зависимостей между слоями:** например, domain не зависит от infrastructure и presentation.
2. **Запрет циклических зависимостей:** модули и пакеты образуют ациклический граф (DAG).
3. **Соглашения об именовании и размещении:** контроллеры лежат в `controllers/`, сервисы заканчиваются на `Service`.
4. **Контроль внешних зависимостей:** запрет прямого использования ORM или HTTP-клиентов вне инфраструктурного слоя.
5. **Границы доменов (bounded contexts):** модуль `orders` обращается к `billing` только через публичный API.

## 3. Примеры архитектурных тестов

### JavaScript (dependency-cruiser)

```javascript
// test/arch/architecture.test.js
const { cruise } = require("dependency-cruiser");
const assert = require("assert");

async function runArchTests() {
  const result = await cruise(["src"], {
    forbidden: [
      {
        name: "no-domain-to-infra",
        severity: "error",
        from: { path: "^src/domain" },
        to: { path: "^src/infrastructure" },
      },
      {
        name: "no-circular",
        severity: "error",
        from: {},
        to: { circular: true },
      },
    ],
  });

  const violations = result.output.summary.violations;
  assert.strictEqual(
    violations.length,
    0,
    `Найдены архитектурные нарушения: ${JSON.stringify(violations, null, 2)}`
  );
}

runArchTests();
```

### Python (import-linter / pytest)

```python
# tests/test_architecture.py
import subprocess

def test_architecture_contracts():
    result = subprocess.run(
        ["lint-imports"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, (
        f"Нарушение архитектурных контрактов:\n{result.stdout}\n{result.stderr}"
    )
```

### Java (ArchUnit)

```java
// src/test/java/com/example/ArchitectureTest.java
package com.example;

import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.lang.ArchRule;
import org.junit.jupiter.api.Test;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;
import static com.tngtech.archunit.library.Architectures.layeredArchitecture;

class ArchitectureTest {

    private final JavaClasses classes = new ClassFileImporter()
        .importPackages("com.example");

    @Test
    void domainShouldNotDependOnInfrastructure() {
        ArchRule rule = noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAPackage("..infrastructure..");
        rule.check(classes);
    }

    @Test
    void layeredArchitectureIsRespected() {
        ArchRule rule = layeredArchitecture()
            .consideringAllDependencies()
            .layer("Presentation").definedBy("..presentation..")
            .layer("Application").definedBy("..application..")
            .layer("Domain").definedBy("..domain..")
            .layer("Infrastructure").definedBy("..infrastructure..")
            .whereLayer("Presentation").mayNotBeAccessedByAnyLayer()
            .whereLayer("Domain").mayOnlyBeAccessedByLayers("Application", "Infrastructure");
        rule.check(classes);
    }
}
```

## 4. Примеры конфигурации архитектурных тестов

### Go (`.go-arch-lint.yml`)

```yaml
# .go-arch-lint.yml
version: 3
workdir: .
allow:
  depOnAnyVendor: false

exclude:
  - "**/*_test.go"

components:
  presentation:
    in: internal/presentation/**
  application:
    in: internal/application/**
  domain:
    in: internal/domain/**
  infrastructure:
    in: internal/infrastructure/**

deps:
  presentation:
    mayDependOn:
      - application
      - domain
  application:
    mayDependOn:
      - domain
  infrastructure:
    mayDependOn:
      - domain
      - application
  domain:
    mayDependOn: []
```

Запуск проверки: `go-arch-lint check`

### Python (`.importlinter`)

```ini
# .importlinter
[importlinter]
root_package = app
include_external_packages = False

[importlinter:contract:layers]
name = Clean Architecture Layers
type = layers
layers =
    app.presentation
    app.application
    app.domain
containers =
    app

[importlinter:contract:domain_independence]
name = Domain must not import infrastructure
type = forbidden
source_modules =
    app.domain
forbidden_modules =
    app.infrastructure
    sqlalchemy
    requests
```

Запуск проверки: `lint-imports`

### TypeScript (`.dependency-cruiser.js`)

```javascript
// .dependency-cruiser.js
/** @type {import('dependency-cruiser').IConfiguration} */
module.exports = {
  forbidden: [
    {
      name: "no-circular",
      severity: "error",
      comment: "Циклические зависимости запрещены",
      from: {},
      to: { circular: true },
    },
    {
      name: "domain-no-infra-or-ui",
      severity: "error",
      comment: "Доменный слой не должен зависеть от инфраструктуры и UI",
      from: { path: "^src/domain" },
      to: { path: "^src/(infrastructure|presentation|ui)" },
    },
    {
      name: "no-orphans",
      severity: "warn",
      from: { orphan: true, pathNot: ["\\.d\\.ts$", "index\\.ts$"] },
      to: {},
    },
    {
      name: "not-to-test",
      severity: "error",
      from: { pathNot: "\\.(spec|test)\\.ts$" },
      to: { path: "\\.(spec|test)\\.ts$" },
    },
  ],
  options: {
    doNotFollow: { path: "node_modules" },
    tsPreCompilationDeps: true,
    tsConfig: { fileName: "tsconfig.json" },
  },
};
```

Запуск проверки: `npx depcruise src --config .dependency-cruiser.js`

## 5. Рекомендации по внедрению в агентский цикл

1. **Запускайте ArchTests в одном шаге с unit-тестами** перед завершением любой задачи агента.
2. **Формулируйте понятные сообщения об ошибках:** агент должен видеть, какой файл, какой импорт и какое правило нарушены.
3. **Вводите правила постепенно:** начинайте с критических границ (зависимости слоёв, запрет циклов) и добавляйте новые по мере рефакторинга.
4. **Не позволяйте агенту ослаблять конфиг:** изменения в файлах правил (`.importlinter`, `.go-arch-lint.yml`, `.dependency-cruiser.js`, `ArchitectureTest.java`) должны требовать ручного ревью.

## 6. Проблематика использования ИИ-агентов без внешнего архитектурного контроля

При автономной работе ИИ-агентов над кодовой базой опора исключительно на текстовые промпты и системные инструкции не гарантирует сохранность архитектуры. Без внешнего детерминированного контроля возникают три ключевых риска:

### 1. Риск галлюцинаций

- **Несуществующие абстракции и зависимости:** агент может «придумать» несуществующие сервисы, интерфейсы, модули или методы библиотек и попытаться импортировать их напрямую.
- **Ложное соблюдение правил:** даже если в промпте указано следовать Clean Architecture или DDD, языковая модель может сгенерировать правдоподобный, но архитектурно неверный код, ссылаясь на выдуманные паттерны проекта.
- **Накопление техдолга при итерациях:** в длинных цепочках правок агент теряет часть контекста и начинает изобретать дублирующие утилиты вместо переиспользования существующих.

### 2. Нарушение изоляции слоёв

- **Скрытые обратные зависимости:** пытаясь быстро решить локальную задачу, агент часто выбирает «короткий путь» — например, импортирует инфраструктурный адаптер БД или HTTP-клиент прямо в доменный слой.
- **Циклические зависимости и размывание границ:** без ограничений графа зависимостей модули быстро начинают ссылаться друг на друга, нарушая границы bounded contexts и усложняя тестирование.
- **Утечка деталей реализации:** бизнес-логика начинает зависеть от конкретных фреймворков, ORM-моделей или DTO транспортного уровня, что делает последующий рефакторинг и замену зависимостей крайне дорогими.

### 3. Необходимость автоматических проверок

- **Детерминированность вместо вероятностных инструкций:** промпт — это рекомендация, которую модель может проигнорировать; ArchTests — это исполняемый контракт, который объективно блокирует некорректные изменения.
- **Замкнутый цикл самоисправления:** автоматический запуск проверок в локальном окружении агента и в CI/CD даёт точную машинно-читаемую ошибку (файл, нарушенный импорт, правило), позволяя агенту сразу исправить проблему без участия человека.
- **Масштабирование агентской разработки:** когда несколько агентов параллельно вносят правки в один репозиторий, только автоматический архитектурный контроль гарантирует, что система останется целостной и поддерживаемой.

## 7. Контроль графа связей и графа импортов

В агентской разработке ключевая задача ArchTests — это строгий статический контроль **графа связей** (dependency graph) и **графа импортов** (import graph) проекта. В отличие от unit-тестов, которые проверяют поведение отдельных функций, анализ графа предотвращает структурные нарушения ещё до запуска приложения.

- **Проверка направленности рёбер:** каждый импорт рассматривается как направленное ребро графа. Правила фиксируют, какие слои и модули имеют право ссылаться друг на друга, а какие связи строго запрещены (например, `domain -> infrastructure`).
- **Ацикличность (DAG):** автоматический поиск циклов в графе импортов не даёт агенту создавать взаимные зависимости между пакетами, которые усложняют сборку, тестирование и рефакторинг.
- **Контроль транзитивных и косвенных зависимостей:** граф позволяет выявлять нарушения, когда запрещённый модуль проникает в слой опосредованно через промежуточную обёртку или реэкспорт.
- **Точная диагностика для ИИ-агента:** при нарушении правила инструмент возвращает конкретную цепочку импортов (источник → цель → нарушенный контракт). Это позволяет агенту локализовать и исправить архитектурную ошибку за одну итерацию.
- **Поддерживаемые инструменты и примеры в документе:** контроль графа связей и импортов реализуется через конфигурации из раздела 4 — **Go** (`.go-arch-lint.yml`), **Python** (`.importlinter` и пример запуска в pytest из раздела 3) и **TypeScript** (`.dependency-cruiser.js`).
