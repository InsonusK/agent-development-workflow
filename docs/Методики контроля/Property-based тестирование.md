# Property-based тестирование

**Property-based тестирование (PBT)** — это подход к тестированию программного обеспечения, при котором [разработчик](../Ролевая%20модель%20ИИ-агентов.md#4-разработчик-coder--worker) или [тестировщик](../Ролевая%20модель%20ИИ-агентов.md#3-тестировщик--верификатор-qa--tdd) определяет общие свойства (инварианты), которые должны выполняться для любого набора входных данных, а не проверяет конкретные примеры (как в традиционном unit-тестировании).

## Суть методики

В классическом example-based тестировании вы пишете тест для конкретных значений: `testAdd(2, 3) -> 5`.

В property-based тестировании вы формулируете правило (инвариант), которое верно для всех возможных валидных вводов. Тестовый фреймворк автоматически генерирует сотни или тысячи случайных входных данных (включая граничные случаи вроде пустых строк, нулей, отрицательных чисел, переполнений) и проверяет выполнение свойства.

Если тест падает, фреймворк выполняет процедуру shrinking (уменьшения) — автоматически находит минимальный набор данных, при котором тест всё ещё падает, что значительно упрощает отладку.

---

## Примеры на разных языках программирования

### 1. Go

В Go популярна библиотека `pgregory.net/rapid`:

```go
func TestAddCommutative(t *testing.T) {
	rapid.Check(t, func(t *rapid.T) {
		a := rapid.Int().Draw(t, "a")
		b := rapid.Int().Draw(t, "b")
		if a+b != b+a {
			t.Fatalf("commutativity failed")
		}
	})
}
```

### 2. Python

В Python стандартом де-факто является библиотека Hypothesis:

```python
@given(st.lists(st.integers()))
def test_list_reversal_twice(xs):
    assert list(reversed(list(reversed(xs)))) == xs
```

### 3. TypeScript

В TypeScript лидером является библиотека `fast-check`:

```typescript
fc.assert(
  fc.property(fc.string(), (s) => {
    return s.split('').reverse().reverse().join('') === s;
  })
);
```

### 4. .NET (C#)

В .NET используется библиотека FsCheck:

```csharp
[Property]
public Property SortingMaintainsOrder(int[] xs)
{
    var sorted = xs.OrderBy(x => x).ToArray();
    bool isSorted = sorted.Zip(sorted.Skip(1), (a, b) => a <= b).All(x => x);
    return isSorted.ToProperty();
}
```
