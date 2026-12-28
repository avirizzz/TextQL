# Canteen Management: requirements

Upload this file in TextQL chat (paperclip) and ask: **"Design a database for the attached requirements."**
It is small on purpose. See "Gaps to fill later" at the bottom for what to add afterwards.

## About us
A company canteen that serves breakfast and lunch. We track menu, orders and stock on paper and want one database.

## What we need to store
1. **Menu items**: name, category (breakfast, lunch, snack, drink), price, whether it is available today.
2. **Customers**: full name, employee code, phone.
3. **Orders**: customer, order date and time, status (placed, served, cancelled), payment method (cash, card, wallet).
4. **Order items**: which menu items were in an order, and the quantity.
5. **Ingredients**: name, unit (kg, litre, piece), quantity in stock.
6. **Suppliers**: name, phone, what they supply.

## Rules
- Money is stored as integer cents.
- An order has at least one item.
- Cancelled orders do not count as sales.

## Reports we want on day one
- Sales per day and per category.
- Top 10 selling items this month.
- Ingredients running low.

## Gaps to fill later (intentionally missing)
Try adding these through the SSH terminal after the database exists. Suggested names are exact.

| Add | Where | Type | Why |
|---|---|---|---|
| `is_vegetarian` | `menu_items` column | INTEGER (0/1) | Filter the menu |
| `calories` | `menu_items` column | INTEGER | Health info |
| `reorder_level` | `ingredients` column | REAL | Flag low stock automatically |
| `cost_cents` | `menu_items` column | INTEGER | Profit = price minus cost |
| `discount_cents` | `orders` column | INTEGER | Offers and coupons |
| `feedback` | new table | `order_id`, `rating` (1-5), `comment` | Customer reviews |
| `menu_ingredients` | new table | `menu_item_id`, `ingredient_id`, `quantity` | Know what each dish uses |
| `purchases` | new table | `supplier_id`, `ingredient_id`, `quantity`, `cost_cents`, `purchase_date` | Stock coming in |

## How to add them with SSH
Open the **Terminal** tab on this workspace. Every change asks for `yes` first.
```
ask add an is_vegetarian column to menu_items, default 0
ask add a reorder_level column to ingredients
ask add a discount_cents column to orders, default 0
ask create a feedback table with order_id, rating from 1 to 5, and comment
ask create a purchases table linked to suppliers and ingredients
```
Or type SQL yourself:
```
ALTER TABLE menu_items ADD COLUMN is_vegetarian INTEGER DEFAULT 0;
SELECT name, quantity FROM ingredients WHERE quantity < reorder_level;
```
Check the result with `\d menu_items` and `.tables`.
