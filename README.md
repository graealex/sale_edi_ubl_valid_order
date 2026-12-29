# Quotation and Order PDFs: Valid Peppol Order Data

Odoo 20 embeds the data of a quotation or order in its PDF as a Peppol BIS 3 order (`<number>_ubl_bis3.xml`, module
`sale_edi_ubl`), so that the recipient's software can read it. That data does not pass the rules Peppol publishes
for an order (`PEPPOLBIS-T01.sch`): a validator or viewer reports every such file as faulty.

Of 473 quotations and orders checked on 29.12.2026, all 473 broke at least one rule. With this module:

- **PEPPOL-T01-B07204:** Odoo gives the seller a tax scheme (`PartyTaxScheme`), which the seller of an order does not
  have. The module leaves it out; the seller's VAT number stays in its electronic address.
- **PEPPOL-T01-B21702:** Odoo writes the tax total with its breakdown by rate (`TaxSubtotal`); an order has the amount
  only. The module writes the amount only.
- **PEPPOL-T01-R004:** Odoo gives a line with a negative amount (a discount line, also one made with the "Discount"
  button) the quantity -1. The module writes it as a discount on the document (`AllowanceCharge`) with the text of
  the line as its reason, and takes it into the totals.
- **PEPPOL-T01-B03701:** A buyer without VAT number or other identifier has no electronic address, which an order must
  have. The PDF of such an order gets no order data.
- **PEPPOL-T01-B00108:** An order without a line has no order line, which an order must have. Its PDF gets no order
  data either.

The PDF itself and the amounts of the order do not change.

## Tests

`odoo-bin -d <test database> -u sale_edi_ubl_valid_order --test-tags /sale_edi_ubl_valid_order --stop-after-init`
