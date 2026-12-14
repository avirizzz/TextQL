# TextQL evaluation (live)
_2026-12-14T12:45:30+00:00_

| metric | value |
|---|---|
| questions | 60 |
| execution accuracy | 41.7% |
| table recall | 90.8% |
| unanswered | 3 |
| hallucinated tables | 0.0% |
| hallucinated columns | 1.7% |
| avg retries | 0.0 |
| latency p50 / p95 | 20334 / 32882 ms |
| avg tokens | 1754 |
| cost / question | $0.0006 |

## By difficulty
| difficulty | n | accuracy |
|---|---|---|
| ambiguous | 10 | 0.0% |
| easy | 13 | 76.9% |
| hard | 17 | 29.4% |
| medium | 20 | 50.0% |

## Failed questions
- **q08** How many orders were fulfilled? — wrong result
- **q10** How many flagship stores are there? — wrong result
- **q11** How many orders came through the web channel? — wrong result
- **q16** How many stores are in each region? — wrong result
- **q18** Which five products sold the most units on fulfilled orders? — wrong result
- **q19** How many customers belong to each segment? — wrong result
- **q20** How many products does each category have? — wrong result
- **q21** How many orders were fulfilled in South region stores in 2025? — wrong result
- **q22** What is the total refund amount by return reason? — wrong result
- **q26** How many orders were placed each month of 2024? — wrong result
- **q27** Which stores have at least one product with zero stock on hand? — wrong result
- **q30** How many pickup-in-store orders were fulfilled in 2026? — wrong result
- **q31** What is the total gross merchandise sales on fulfilled orders in 2025? — wrong result
- **q35** Rank product categories by units sold on fulfilled orders. — wrong result
- **q36** What is the top-selling product by units in each category on fulfilled orders? — wrong result
- **q37** Which stores had captured revenue above the average store in 2025? — wrong result
- **q39** What is the unit return rate percentage by product category on fulfilled orders? — wrong result
- **q40** What share of delivered parcels arrived on or before the promised date, by carrier? — wrong result
- **q41** What is the average number of days to resolve a support ticket, by topic? — wrong result
- **q43** Which products were never returned by a customer? — wrong result
- **q44** For each region, what share of 2025 captured revenue came from it? — wrong result
- **q45** How many South region products are at or below their reorder point, grouped by store? — wrong result
- **q47** For each year, which sales channel had the most fulfilled orders? — wrong result
- **q48** What is the average order value for orders that used a promotion versus those that did not? — wrong result
- **q50** Which stores have more low-stock products (on hand at or below reorder point) than the average store? — wrong result
- **q51** What are our best customers? — wrong result
- **q52** How are sales doing? — wrong result
- **q53** Which store performs best? — wrong result
- **q54** Show me the problem products. — wrong result
- **q55** How many active customers do we have? — wrong result
- **q56** What was the revenue last quarter? — wrong result
- **q57** Which region is the biggest? — wrong result
- **q58** Are deliveries slow? — wrong result
- **q59** Who are the top sellers? — wrong result
- **q60** What did we sell in the South? — wrong result
