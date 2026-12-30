# DA - Дельта-артефакт бизнес-изменений: Интернет-магазин (Оформление и оплата заказа)

## Метаданные

- **Результат какого процесса:** [Event Storming (этап ES)](../event%20storming.md) на основании [input](./input.md).
- **На вход какого процесса подается:** [ARCH - Декомпозиция системы](https://docs.google.com/document/d/1e7-knUxtIa2siC3AQdUJZvb_xurtEVGCKstEAQnSlRg/edit?usp=drivesdk&ouid=109305483963438167671), [DBL - Business Layer](https://docs.google.com/document/d/1EoXA_zkStNK6SqZ3DEsUGXJnYhKftDxtgottAkFvL_Y/edit?usp=drivesdk&ouid=109305483963438167671).
- **Применяемые регламенты:** [Регламенты](../../../Регламенты.md#41-event-storming-этап-es-и-бизнес-артефакты-da-bl), раздел 4.1 «Event Storming (этап ES) и бизнес-артефакты».
- **Шаблон:** [DA - Дельта-артефакт бизнес-изменений](../template/DA%20-%20Дельта-артефакт%20бизнес-изменений.md).

## 1. Паспорт дельты

- **ID итерации / версия:** DA-2026-12-24-checkout-v1
- **Контекст / Bounded Context:** Cart, Ordering, Inventory, Payment, Shipping, Notification
- **Источник (Input):** [input](./input.md)
- **Тип изменения:** Новая функциональность (базовый сквозной процесс оформления и оплаты заказа)
- **Статус:** Пример / Черновик (соответствует каркасу DA)

## 2. Резюме бизнес-изменений

Результат сессии Event Storming для модуля оформления и оплаты заказов в интернет-магазине. Модель охватывает путь клиента от выбора товаров и формирования корзины до успешной оплаты, передачи заказа в доставку и отправки уведомления, включая компенсационные сценарии (отсутствие товара, ошибка оплаты).

## 3. Модель Event Storming (Дельта)

### 3.1. События предметной области (Domain Events) — строго в прошедшем времени

| Статус | Код | Название события (прошедшее время) | Триггер / Команда | Агрегат | Бизнес-значение / Инвариант |
| :---: | :---: | --- | --- | --- | --- |
| Added | EVT-01 | Товар добавлен в корзину (`ItemAddedToCart`) | `AddItemToCart` | `Cart` | Позиция добавлена в корзину |
| Added | EVT-02 | Оформление заказа инициировано (`CheckoutInitiated`) | `InitiateCheckout` | `Cart / Order` | Начало чекаута |
| Added | EVT-03 | Адрес доставки указан (`ShippingAddressProvided`) | `ProvideShippingAddress` | `Order` | Зафиксирован адрес доставки |
| Added | EVT-04 | Стоимость доставки рассчитана (`ShippingCostCalculated`) | `CalculateShippingCost` | `Shipping` | Определён тариф доставки |
| Added | EVT-05 | Способ оплаты выбран (`PaymentMethodSelected`) | `SelectPaymentMethod` | `Order` | Выбран платёжный метод |
| Added | EVT-06 | Заказ создан (`OrderPlaced`) | `PlaceOrder` | `Order` | Статус `Created` |
| Added | EVT-07 | Наличие товаров проверено (`InventoryAvailabilityChecked`) | `ReserveStock` | `Inventory` | Проверка остатков перед резервом |
| Added | EVT-08 | Товары зарезервированы (`StockReserved`) / Недостаточно (`StockReservationFailed`) | `ReserveStock` | `Inventory` | Временный резерв на 20 мин или отказ |
| Added | EVT-09 | Платёж инициирован (`PaymentInitiated`) | `InitiatePayment` | `Payment` | Переход в `Awaiting Payment` |
| Added | EVT-10 | Оплата прошла (`PaymentSucceeded`) / Ошибка (`PaymentFailed`) | `ProcessPaymentResult` | `Payment` | Результат от платёжного шлюза |
| Added | EVT-11 | Резерв подтверждён (`StockCommitted`) / Снят (`StockReleased`) | `CommitStock / ReleaseStock` | `Inventory` | Списание или освобождение резерва |
| Added | EVT-12 | Заказ подтверждён (`OrderConfirmed`) / Отменён (`OrderCancelled`) | `ConfirmOrder / CancelOrder` | `Order` | Статус `Paid` или отмена |
| Added | EVT-13 | Отправление создано (`ShipmentCreated`) | `CreateShipment` | `Shipment` | Передача заказа в службу доставки |
| Added | EVT-14 | Подтверждение отправлено (`OrderConfirmationEmailSent`) | `SendOrderConfirmationEmail` | `Notification` | Email-уведомление клиенту |

### 3.2. Команды (Commands)

| Статус | Код | Команда | Актор / Инициатор | Целевой агрегат | Порождаемые события | Предусловия / Ограничения |
| :---: | :---: | --- | --- | --- | --- | --- |
| Added | CMD-01 | `AddItemToCart` | Клиент | `Cart` | EVT-01 | Товар доступен к заказу |
| Added | CMD-02 | `InitiateCheckout` | Клиент | `Cart / Order` | EVT-02 | Корзина не пуста |
| Added | CMD-03 | `ProvideShippingAddress` | Клиент | `Order` | EVT-03 | Валидный адрес доставки |
| Added | CMD-04 | `CalculateShippingCost` | Система | `Shipping` | EVT-04 | Указан адрес |
| Added | CMD-05 | `SelectPaymentMethod` | Клиент | `Order` | EVT-05 | Карта, СБП или оплата при получении |
| Added | CMD-06 | `PlaceOrder` | Клиент | `Order` | EVT-06 | Цены и наличие проверены |
| Added | CMD-07 | `ReserveStock` | Система | `Inventory` | EVT-07, EVT-08 | Достаточный остаток |
| Added | CMD-08 | `InitiatePayment` | Система | `Payment` | EVT-09 | Резерв активен |
| Added | CMD-09 | `ProcessPaymentResult` | Платёжный шлюз | `Payment` | EVT-10 | Входящий callback от шлюза |
| Added | CMD-10 | `CommitStock / ReleaseStock` | Система | `Inventory` | EVT-11 | По результату оплаты |
| Added | CMD-11 | `ConfirmOrder / CancelOrder` | Система | `Order` | EVT-12 | По результату резерва и оплаты |
| Added | CMD-12 | `CreateShipment` | Система | `Shipment` | EVT-13 | Заказ подтверждён (`Paid`) |
| Added | CMD-13 | `SendOrderConfirmationEmail` | Система | `Notification` | EVT-14 | Заказ подтверждён |

### 3.3. Агрегаты (Aggregates) и границы транзакционной целостности

1. **Cart (Корзина):** подбор товаров и формирование черновика заказа.
2. **Order (Заказ):** жизненный цикл заказа, координация оформления (Saga / Process Manager).
3. **Inventory (Склад):** проверка остатков, временное резервирование (20 мин), списание и освобождение резерва.
4. **Payment (Платежи):** интеграция с платёжным шлюзом, учёт транзакций и статусов оплаты.
5. **Shipment (Доставка):** расчёт тарифов, передача заказа курьерской службе, трекинг.
6. **Notification (Уведомления):** формирование и отправка email-сообщений клиенту.

### 3.4. Политики (Policies: «Когда X -> выполнить Y»)

| Статус | Код | Условие (Событие X) | Реакция (Команда Y / Действие) | Асинхронно/Синхронно | Примечания |
| :---: | :---: | --- | --- | --- | --- |
| Added | POL-01 | `ShippingAddressProvided` | `CalculateShippingCost` | Синхронно/Асинхронно | Через внешний сервис расчёта доставки |
| Added | POL-02 | `OrderPlaced` | `ReserveStock` | Асинхронно | В контексте склада |
| Added | POL-03 | `StockReserved` | `InitiatePayment` | Асинхронно | Через платёжный шлюз |
| Added | POL-04 | `StockReservationFailed` | `CancelOrder` | Асинхронно | Уведомить клиента |
| Added | POL-05 | `PaymentSucceeded` | `CommitStock`, `ConfirmOrder`, `CreateShipment`, `SendOrderConfirmationEmail` | Асинхронно | Основной успешный сценарий |
| Added | POL-06 | `PaymentFailed` | `ReleaseStock`, `CancelOrder` | Асинхронно | Компенсация (или повтор оплаты) |

### 3.5. Модели чтения (Read Models)

- **Итоговая сводка корзины / оформления заказа** — состав заказа, скидки, стоимость доставки, итоговая сумма к оплате.
- **Карточка остатков товара** — доступное количество на складе в реальном времени.
- **Статус заказа клиента** — текущий этап (создан, ожидает оплаты, оплачен, передан в доставку, отменён).

### 3.6. Внешние системы (External Systems)

- **Платёжный шлюз (Payment Gateway)** — авторизация и списание средств, возврат коллбэка о статусе платежа.
- **Служба доставки (Shipping Service)** — расчёт стоимости и сроков доставки, создание отправления и получение трек-номера.
- **Сервис уведомлений (Email Service)** — отправка подтверждения заказа и уведомлений об ошибках.

## 4. Открытые вопросы и допущения (Hotspots)

| ID | Тип | Описание | Статус | Ответ пользователя / Решение |
| :---: | :---: | --- | :---: | --- |
| Q-01 | Вопрос | TTL резерва товара: сколько минут удерживать резерв, пока клиент вводит данные карты и проходит 3DS? | Открыт | Требуется уточнение (в Input ориентир: 20 мин) |
| Q-02 | Вопрос | Повторная оплата: разрешать ли клиенту повторить списание при `PaymentFailed` до снятия резерва? | Открыт | Требуется уточнение |
| Q-03 | Вопрос | Частичная отгрузка: как обрабатывать ситуацию, когда доступна только часть позиций из заказа? | Открыт | Требуется уточнение |
| Q-04 | Риск | Идемпотентность: как гарантировать отсутствие двойного списания и двойной отправки email при повторных коллбэках? | Открыт | Передать в ARCH / C |

## 5. Визуализация процесса (BPMN / Mermaid)

**A. Цепочка Event Storming (поток элементов):**

```mermaid
flowchart LR
  Cust[Клиент] --> CMD[PlaceOrder]
  CMD --> AGG[Order]
  AGG --> EVT[OrderPlaced]
  EVT --> POL[POL-02: ReserveStock]
  POL --> INV[Inventory]
  INV --> RES[StockReserved]
  RES --> PAY[POL-03: InitiatePayment]
```

**B. BPMN-схема сквозного процесса оформления и оплаты (Swimlanes):**

```mermaid
flowchart TD
  subgraph Pool_Client [Пул: Клиент]
    C_Start((Старт)) --> C_Cart[Добавить товары и начать оформление]
    C_Cart --> C_Addr[Указать адрес и способ оплаты]
    C_Addr --> C_Place[Оформить заказ PlaceOrder]
    C_End((Получить статус заказа))
  end

  subgraph Pool_Domain [Пул: Ordering / Inventory / Payment]
    D_Reserve[Резервирование товаров ReserveStock] --> D_ResGate{В наличии?}
    D_ResGate -->|Нет| D_Cancel1[CancelOrder] --> C_End
    D_ResGate -->|Да| D_Pay[InitiatePayment]
    D_Pay --> D_PayGate{Оплата успешна?}
    D_PayGate -->|Нет| D_Release[ReleaseStock и CancelOrder] --> C_End
    D_PayGate -->|Да| D_Commit[CommitStock и ConfirmOrder]
    D_Commit --> D_Ship[CreateShipment]
    D_Commit --> D_Notify[SendOrderConfirmationEmail]
  end

  subgraph Pool_Ext [Пул: Внешние системы]
    E_PG[Payment Gateway]
    E_Ship[Shipping Service]
    E_Email[Email Service]
  end

  C_Place -.-> D_Reserve
  D_Pay -.-> E_PG
  E_PG -.- Callback .-> D_PayGate
  D_Ship -.-> E_Ship
  D_Notify -.-> E_Email
  D_Commit -.-> C_End
```

## 6. Трассируемость и критерии готовности (DoD для этапа ES)

- [x] Все [Domain Events](../../../glossary/Доменные%20события%20%28Domain%20Events%29%20—%20примеры%20на%20C%23.md) сформулированы в прошедшем времени.
- [ ] Все открытые вопросы (Hotspots) закрыты или явно переданы в [SCD - Spec & Contract Design](https://docs.google.com/document/d/1TIgbqvMJO8N6_70743zDhnu_vq0NxGxjV13kYSpsKYA/edit?usp=drivesdk&ouid=109305483963438167671).
- [x] Границы [агрегатов](../../../glossary/Агрегат%20%28Aggregate%29%20—%20примеры%20на%20C%23.md) не пересекаются.
- [x] Указаны ссылки на [Регламенты](../../../Регламенты.md) и входной документ.
- [ ] Артефакт утверждён [оператором (человеком)](../../../Ролевая%20модель%20ИИ-агентов.md#оператор-пользователь--человек) для запуска [ARCH - Декомпозиция системы](https://docs.google.com/document/d/1e7-knUxtIa2siC3AQdUJZvb_xurtEVGCKstEAQnSlRg/edit?usp=drivesdk&ouid=109305483963438167671) и [DBL - Business Layer](https://docs.google.com/document/d/1EoXA_zkStNK6SqZ3DEsUGXJnYhKftDxtgottAkFvL_Y/edit?usp=drivesdk&ouid=109305483963438167671).
- [x] Пустые/незатронутые разделы явно помечены как «Не изменяется / Не применяется (N/A)».
- [x] Добавлена BPMN-схема процесса в разделе 5.
