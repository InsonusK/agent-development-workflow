# Агрегат (Aggregate) — примеры на C#

## 1. Назначение и границы
Агрегат в Domain-Driven Design (DDD) — это кластер связанных доменных объектов (сущностей и объектов-значений), который рассматривается как единое целое для целей изменения данных и обеспечения транзакционной целостности.
- **Корень агрегата (Aggregate Root):** единственная точка входа (в примере — `Order`). Внешний код может ссылаться только на корень агрегата и изменять состояние вложенных сущностей исключительно через его публичные методы.
- **Граница консистентности (инварианты):** агрегат гарантирует, что бизнес-правила не будут нарушены ни в одной операции (например, нельзя менять количество позиций в уже оформленном или отменённом заказе).
- **Инкапсуляция:** коллекции и сеттеры внутренних сущностей скрыты (`private` / `internal`), наружу отдаётся только `IReadOnlyCollection<T>`.

## 2. Пример реализации на C# (.NET)
```csharp
namespace Domain.Orders;

public enum OrderStatus
{
    Draft,
    Placed,
    Cancelled
}

// Корень агрегата (Aggregate Root)
public sealed class Order
{
    private readonly List<OrderItem> _items = new();

    public Guid Id { get; }
    public OrderStatus Status { get; private set; }
    public IReadOnlyCollection<OrderItem> Items => _items.AsReadOnly();

    public decimal TotalAmount => _items.Sum(i => i.TotalPrice);

    public Order(Guid id)
    {
        Id = id;
        Status = OrderStatus.Draft;
    }

    // Единственный способ добавить позицию
    public void AddItem(Guid productId, int quantity, decimal unitPrice)
    {
        EnsureCanBeModified();

        var existingItem = _items.FirstOrDefault(i => i.ProductId == productId);
        if (existingItem is not null)
        {
            existingItem.IncreaseQuantity(quantity);
            return;
        }

        _items.Add(new OrderItem(productId, quantity, unitPrice));
    }

    // Изменение количества проходит через границу агрегата Order
    public void ChangeItemQuantity(Guid productId, int newQuantity)
    {
        EnsureCanBeModified();

        var item = _items.FirstOrDefault(i => i.ProductId == productId)
            ?? throw new InvalidOperationException($"Позиция с товаром {productId} не найдена в заказе.");

        item.SetQuantity(newQuantity);
    }

    public void Place()
    {
        EnsureCanBeModified();

        if (_items.Count == 0)
            throw new InvalidOperationException("Нельзя оформить пустой заказ.");

        Status = OrderStatus.Placed;
    }

    private void EnsureCanBeModified()
    {
        if (Status != OrderStatus.Draft)
            throw new InvalidOperationException($"Заказ в статусе {Status} нельзя изменять.");
    }
}

// Внутренняя сущность агрегата
public sealed class OrderItem
{
    public Guid ProductId { get; }
    public int Quantity { get; private set; }
    public decimal UnitPrice { get; }
    public decimal TotalPrice => Quantity * UnitPrice;

    // Конструктор internal, чтобы нельзя было создать позицию в обход Order
    internal OrderItem(Guid productId, int quantity, decimal unitPrice)
    {
        if (quantity <= 0)
            throw new ArgumentOutOfRangeException(nameof(quantity), "Количество должно быть больше нуля.");
        if (unitPrice < 0)
            throw new ArgumentOutOfRangeException(nameof(unitPrice), "Цена не может быть отрицательной.");

        ProductId = productId;
        Quantity = quantity;
        UnitPrice = unitPrice;
    }

    // Методы изменения помечены как internal — доступны только внутри сборки/агрегата Order
    internal void SetQuantity(int newQuantity)
    {
        if (newQuantity <= 0)
            throw new ArgumentOutOfRangeException(nameof(newQuantity), "Количество должно быть больше нуля.");

        Quantity = newQuantity;
    }

    internal void IncreaseQuantity(int delta)
    {
        if (delta <= 0)
            throw new ArgumentOutOfRangeException(nameof(delta), "Увеличение должно быть положительным.");

        Quantity += delta;
    }
}
```

## 3. Организация кода в проектах (.csproj vs папки)
- **Классический подход:** один проект `Domain.csproj`, внутри которого агрегаты разделены по папкам и пространствам имён (`Domain/Orders`, `Domain/Customers`). Архитектурные границы проверяются тестами (например, `NetArchTest` / `ArchUnitNET`).
- **Изоляция через отдельные проекты:** вынос каждого агрегата в отдельный `.csproj` допустим в крупных системах или при жёсткой агентной разработке для контроля компилятором, но увеличивает накладные расходы на управление зависимостями.

## 4. Почему доменные события хранятся в памяти агрегата, а не пишутся сразу в таблицу Outbox через ORM
Вместо создания записей Outbox через ORM прямо внутри бизнес-методов, агрегат накапливает [доменные события](./Доменные%20события%20%28Domain%20Events%29%20—%20примеры%20на%20C%23.md) в памяти (во внутренней коллекции). Инфраструктурный слой забирает их и сохраняет только на этапе фиксации изменений (например, в `SaveChangesAsync`).
- **Отделение домена от инфраструктуры и транспорта:** агрегат не знает о существовании базы данных, ORM, таблиц Outbox, брокеров сообщений или HTTP-клиентов. Бизнес-логика лишь фиксирует факт произошедшего изменения.
- **Гибкость доставки:** при сохранении инфраструктура может выбрать любой механизм обработки или их комбинацию без изменения кода агрегата — отправить уведомление в памяти через **MediatR**, выполнить **REST**-вызов во внешний сервис или записать событие в таблицу **Transactional Outbox** в той же транзакции БД.
- **Тестируемость и чистота границ:** доменную модель и её инварианты можно тестировать изолированными модульными тестами без поднятия БД, настройки ORM или мокирования таблиц Outbox.
- **Сохранность транзакционности:** при использовании паттерна Transactional Outbox запись состояния агрегата и извлечённых из памяти событий всё равно выполняется атомарно в рамках одной транзакции БД, но ответственность за это остаётся на инфраструктурном слое.

## 5. Связанные документы
- См. также: [Доменные события (Domain Events) — примеры на C#](./Доменные%20события%20%28Domain%20Events%29%20—%20примеры%20на%20C%23.md)
