# Доменные события (Domain Events)

## 1. Назначение

Доменное событие — это неизменяемый объект, фиксирующий факт того, что в предметной области **уже произошло** значимое бизнес-изменение. Названия событий всегда формулируются в прошедшем времени (например, `OrderPlaced`, `OrderItemQuantityChanged`).

[Агрегаты](./Агрегат%20%28Aggregate%29%20—%20примеры%20на%20C%23.md) используют доменные события для взаимодействия с другими агрегатами и внешними системами **без прямых ссылок друг на друга** и без нарушения инкапсуляции.

## 2. Пример реализации на C# (.NET)

```csharp
namespace Domain.Common;

public interface IDomainEvent
{
    DateTime OccurredOnUtc { get; }
}

public abstract class AggregateRoot
{
    private readonly List<IDomainEvent> _domainEvents = new();
    public IReadOnlyCollection<IDomainEvent> DomainEvents => _domainEvents.AsReadOnly();

    protected void RaiseDomainEvent(IDomainEvent domainEvent)
    {
        _domainEvents.Add(domainEvent);
    }

    public void ClearDomainEvents()
    {
        _domainEvents.Clear();
    }
}
```

### Определение событий и их генерация в [агрегате](./Агрегат%20%28Aggregate%29%20—%20примеры%20на%20C%23.md) `Order`

```csharp
using Domain.Common;

namespace Domain.Orders;

public sealed record OrderPlaced(
    Guid OrderId,
    decimal TotalAmount,
    DateTime OccurredOnUtc) : IDomainEvent;

public sealed record OrderItemQuantityChanged(
    Guid OrderId,
    Guid ProductId,
    int OldQuantity,
    int NewQuantity,
    DateTime OccurredOnUtc) : IDomainEvent;

public sealed class Order : AggregateRoot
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

    public void ChangeItemQuantity(Guid productId, int newQuantity)
    {
        EnsureCanBeModified();

        var item = _items.FirstOrDefault(i => i.ProductId == productId)
            ?? throw new InvalidOperationException($"Позиция {productId} не найдена.");

        var oldQuantity = item.Quantity;
        item.SetQuantity(newQuantity);

        // Фиксируем факт изменения
        RaiseDomainEvent(new OrderItemQuantityChanged(
            Id,
            productId,
            oldQuantity,
            newQuantity,
            DateTime.UtcNow));
    }

    public void Place()
    {
        EnsureCanBeModified();

        if (_items.Count == 0)
            throw new InvalidOperationException("Нельзя оформить пустой заказ.");

        Status = OrderStatus.Placed;

        // Фиксируем факт оформления заказа
        RaiseDomainEvent(new OrderPlaced(Id, TotalAmount, DateTime.UtcNow));
    }

    private void EnsureCanBeModified()
    {
        if (Status != OrderStatus.Draft)
            throw new InvalidOperationException($"Заказ в статусе {Status} нельзя изменять.");
    }
}
```

## 3. Как события обрабатываются снаружи

После сохранения [агрегата](./Агрегат%20%28Aggregate%29%20—%20примеры%20на%20C%23.md) в БД (например, в перехвате `SaveChangesAsync` в EF Core или через паттерн Transactional Outbox) инфраструктурный слой забирает события из `DomainEvents`, очищает список через `ClearDomainEvents()` и публикует их подписчикам (например, через MediatR):

```csharp
// Обработчик в другом модуле/слое (не зависит от внутренностей Order)
public sealed class OrderPlacedHandler
{
    public Task Handle(OrderPlaced notification, CancellationToken ct)
    {
        // Например: зарезервировать товары на складе или отправить уведомление клиенту
        return Task.CompletedTask;
    }
}
```

## 4. Связанные документы

- См. также: [Агрегат (Aggregate) — примеры на C#](./Агрегат%20%28Aggregate%29%20—%20примеры%20на%20C%23.md)

