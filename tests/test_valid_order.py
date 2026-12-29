from lxml import etree

from odoo import Command
from odoo.tests import TransactionCase, tagged

NS = {
    "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
    "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
}


@tagged("post_install", "-at_install")
class TestValidOrder(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.customer = cls.env["res.partner"].create({
            "name": "Kunde GmbH", "is_company": True, "street": "Hauptstr. 1", "zip": "97421", "city": "Schweinfurt",
            "country_id": cls.env.ref("base.de").id, "vat": "DE136695976",
        })
        cls.product = cls.env["product.product"].create({"name": "Leistung", "type": "service", "list_price": 100.0})
        cls.tax = cls.env.company.account_sale_tax_id

    def order(self, partner, lines):
        return self.env["sale.order"].create({
            "partner_id": partner.id,
            "order_line": [
                Command.create({"product_id": self.product.id, "name": name, "product_uom_qty": qty, "price_unit": price, "tax_ids": [Command.set(self.tax.ids)]})
                for name, qty, price in lines
            ],
        })

    def tree(self, order):
        builders = order._get_edi_builders()
        self.assertEqual([builder._name for builder in builders], ["sale.edi.xml.ubl_bis3"])
        return etree.fromstring(builders[0]._export_order(order))

    def amount(self, tree, path):
        return float(tree.findtext(path, namespaces=NS))

    def test_elements_an_order_does_not_have(self):
        tree = self.tree(self.order(self.customer, [("Tag 1", 2, 100.0)]))
        self.assertFalse(tree.findall("cac:SellerSupplierParty/cac:Party/cac:PartyTaxScheme", NS))
        self.assertTrue(tree.findtext("cac:SellerSupplierParty/cac:Party/cbc:EndpointID", namespaces=NS))
        self.assertFalse(tree.findall("cac:TaxTotal/cac:TaxSubtotal", NS))
        self.assertTrue(tree.findtext("cac:TaxTotal/cbc:TaxAmount", namespaces=NS))
        self.assertTrue(tree.findall("cac:BuyerCustomerParty/cac:Party/cac:PartyTaxScheme", NS), "the buyer keeps its tax scheme")

    def test_negative_line_becomes_an_allowance(self):
        order = self.order(self.customer, [("Tag 1", 2, 100.0), ("Tag 2", 1, 50.0), ("Rabatt", 1, -25.0)])
        tree = self.tree(order)
        quantities = [float(q.text) for q in tree.findall("cac:OrderLine/cac:LineItem/cbc:Quantity", NS)]
        self.assertEqual(quantities, [2.0, 1.0])
        allowances = tree.findall("cac:AllowanceCharge", NS)
        self.assertEqual(len(allowances), 1)
        self.assertEqual(allowances[0].findtext("cbc:ChargeIndicator", namespaces=NS), "false")
        self.assertEqual(float(allowances[0].findtext("cbc:Amount", namespaces=NS)), 25.0)
        self.assertEqual(allowances[0].findtext("cbc:AllowanceChargeReason", namespaces=NS), "Rabatt")
        total = "cac:AnticipatedMonetaryTotal/cbc:%s"
        self.assertEqual(self.amount(tree, total % "LineExtensionAmount"), 250.0)
        self.assertEqual(self.amount(tree, total % "AllowanceTotalAmount"), 25.0)
        self.assertEqual(self.amount(tree, total % "TaxExclusiveAmount"), order.amount_untaxed)
        self.assertEqual(self.amount(tree, "cac:TaxTotal/cbc:TaxAmount"), order.amount_tax)
        self.assertEqual(self.amount(tree, total % "PayableAmount"), order.amount_total)

    def test_order_without_negative_line_has_no_allowance(self):
        tree = self.tree(self.order(self.customer, [("Tag 1", 2, 100.0)]))
        self.assertFalse(tree.findall("cac:AllowanceCharge", NS))
        self.assertFalse(tree.findall("cac:AnticipatedMonetaryTotal/cbc:AllowanceTotalAmount", NS))

    def test_no_data_where_none_can_be_valid(self):
        nobody = self.env["res.partner"].create({"name": "Customer Inc.", "is_company": True, "country_id": self.env.ref("base.us").id})
        self.assertFalse(self.order(nobody, [("Day 1", 1, 100.0)])._get_edi_builders(), "buyer without an electronic address")
        self.assertFalse(self.order(self.customer, [])._get_edi_builders(), "order without a line")
        self.assertFalse(self.order(self.customer, [("Rabatt", 1, -25.0)])._get_edi_builders(), "order of allowances only")
