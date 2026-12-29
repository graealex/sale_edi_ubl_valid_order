from odoo import models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def _get_edi_builders(self):
        """ Leave the Peppol order out of the PDF of an order it cannot be built for. """
        builders = super()._get_edi_builders()
        if len(self) != 1:
            return builders
        return [
            builder for builder in builders
            if builder._name != "sale.edi.xml.ubl_bis3" or builder._sale_order_can_be_exported(self)
        ]
