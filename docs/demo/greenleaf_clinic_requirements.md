# Greenleaf Veterinary Clinic — system requirements

Upload this file in TextQL chat (paperclip) and ask: **"Design a database for the attached requirements."**

## About us
Greenleaf is a two-location veterinary clinic (Riverside and Hilltop). We currently track everything in
spreadsheets and want one database for appointments, patients, treatments and billing.

## What we need to store
1. **Owners** (clients): full name, phone, email, home address, preferred clinic location, date they joined.
2. **Pets** (patients): name, species (dog, cat, rabbit, bird, other), breed, date of birth, sex, weight in kg,
   microchip number (unique, optional). Every pet belongs to exactly one owner; an owner can have many pets.
3. **Staff**: vets, nurses and receptionists. Name, role, email, the location they normally work at, start date,
   whether they are currently active.
4. **Locations**: name, address, phone, opening hours.
5. **Appointments**: pet, vet, location, start time, duration in minutes, reason for visit, and a status
   (booked, checked-in, completed, cancelled, no-show). A vet cannot have two appointments starting at the same time.
6. **Treatments**: what was done during a completed appointment (e.g. vaccination, dental cleaning, x-ray), the
   vet who did it, notes, and the price charged.
7. **Medications and prescriptions**: a catalog of medications (name, unit, price per unit), and prescriptions
   linking a treatment to a medication with dosage instructions and quantity.
8. **Invoices and payments**: one invoice per completed appointment with a total, an issue date and a status
   (open, paid, overdue). Payments record amount, method (card, cash, insurance) and date; an invoice can be paid in parts.
9. **Vaccination reminders**: for each pet and vaccine, the date it is next due.

## Rules
- Money is stored as integer cents. Weights can have decimals.
- Cancelled or no-show appointments never get an invoice.
- Deleting an owner must not silently delete medical history (keep history, block the delete).

## Reports we want on day one
- Today's appointments per vet and location.
- Pets overdue for a vaccination.
- Unpaid and overdue invoices with the owner's contact details.
- Revenue per location per month, and the top 5 treatments by revenue.

## Plans for next year (design should make these easy to add)
- An online booking portal where owners log in and book themselves.
- Pet insurance claims linked to invoices.
- A loyalty programme that gives owners points for every paid invoice.

## Good follow-up questions to try after the first design
- "Why is weight on the pets table instead of on each appointment?"
- "Also track allergies for each pet."
- "How would the loyalty programme fit into this design?"
- "Create the database."
