from odoo import models


class SaleEdiXmlUblBis3(models.AbstractModel):
    _inherit = "sale.edi.xml.ubl_bis3"

    # ---------------------------------------------------------------------------------------------
    # Lines with a negative amount: a document-level allowance instead of a negative quantity
    # (PEPPOL-T01-R004: "Each order line ordered quantity SHALL not be negative")
    # ---------------------------------------------------------------------------------------------

    def _setup_base_lines(self, vals):
        super()._setup_base_lines(vals)
        for base_line in vals["base_lines"]:
            if base_line["quantity"] * base_line["price_unit"] < 0:
                base_line["special_type"] = "global_discount"

    def _add_sale_order_line_nodes(self, document_node, vals):
        lines = [line for line in vals["base_lines"] if not self._ubl_is_global_discount_base_line(line)]
        return super()._add_sale_order_line_nodes(document_node, {**vals, "base_lines": lines})

    def _add_sale_order_allowance_charge_nodes(self, document_node, vals):
        super()._add_sale_order_allowance_charge_nodes(document_node, vals)
        # the base module turns such lines into allowances for invoices only
        self._ubl_add_allowance_charge_nodes_global_discount({**vals, "document_node": document_node, "currency": vals["currency_id"]})
        document_node["cac:AllowanceCharge"] = [
            node for node in document_node["cac:AllowanceCharge"] if not node["_currency"].is_zero(node["cbc:Amount"]["_text"])
        ]
        # One allowance stands for the discount lines of the order: it carries their text instead of
        # a general one, so the reader of the data sees the same reason as the reader of the PDF.
        discounts = [line for line in vals["base_lines"] if self._ubl_is_global_discount_base_line(line)]
        texts = list(dict.fromkeys(" ".join((line.get("name") or "").split()) for line in discounts))
        if len(document_node["cac:AllowanceCharge"]) == 1 and all(texts):
            document_node["cac:AllowanceCharge"][0]["cbc:AllowanceChargeReason"] = {"_text": "; ".join(texts)}

    # ---------------------------------------------------------------------------------------------
    # Elements an order does not have (PEPPOL-T01-B07204, PEPPOL-T01-B21702:
    # "Document MUST NOT contain elements not part of the data model")
    # ---------------------------------------------------------------------------------------------

    def _add_sale_order_seller_supplier_party_nodes(self, document_node, vals):
        super()._add_sale_order_seller_supplier_party_nodes(document_node, vals)
        # the seller of an order has no tax scheme; its VAT number is in the electronic address
        document_node["cac:SellerSupplierParty"]["cac:Party"]["cac:PartyTaxScheme"] = []

    def _add_sale_order_tax_total_nodes(self, document_node, vals):
        super()._add_sale_order_tax_total_nodes(document_node, vals)
        # the tax total of an order is the amount alone, without the breakdown by rate
        for node in document_node.get("cac:TaxTotal") or []:
            node["cac:TaxSubtotal"] = []

    # ---------------------------------------------------------------------------------------------
    # Orders that cannot become a valid Peppol order
    # ---------------------------------------------------------------------------------------------

    def _sale_order_can_be_exported(self, sale_order):
        """ An order needs the buyer's electronic address (PEPPOL-T01-B03701) and at least one line
        (PEPPOL-T01-B00108). The address comes from the VAT number or another identifier of the
        customer; where there is none, no data can be built that passes the rules. """
        if not sale_order.partner_id._get_preferred_routing_identifier_vals():
            return False
        return any(
            not line.display_type and line.product_uom_qty * line.price_unit >= 0
            for line in sale_order.order_line
        )
