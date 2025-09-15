# -*- coding: utf-8 -*-

from odoo import models, fields, api
import json
import ast
import requests
import os

class Inventory(models.Model):
    _name = 'inventory.inventory'
    _description = 'Imported Inventory Data'
    _rec_name = 'title'

    title = fields.Char(string='Title', required=True, readonly=True)
    field_set = fields.Text(string='Fields', readonly=True)
    avg_value = fields.Float(string='Average Value', readonly=True)
    min_value = fields.Float(string='Minimum Value', readonly=True)
    max_value = fields.Float(string='Maximum Value', readonly=True)
    popular_values = fields.Text(string='Most Popular Values', readonly=True)
    inventory_id = fields.Integer(string='ID', readonly=True)
    
    fields_table = fields.Html(string='Fields', compute='_compute_fields_table', sanitize=False)
    popular_values_list = fields.Html(string='Popular values', compute='_compute_popular_values', sanitize=False)
    
    @api.depends('popular_values')
    def _compute_popular_values(self):
        for record in self:
            try:
                data = ast.literal_eval(record.popular_values or "[]")
                rows = "".join(
                    f"<li>{f}</li>" #<tr><td>{f['name']}</td><td>{f['type']}</td></tr>
                    for f in data
                )
                record.popular_values_list = f"""
                    <ul>
                    {rows}
                    </ul>
                """
            except Exception as e:
                record.popular_values_list = "<p style='color:red;'>Invalid field data</p>"
    
    @api.depends('field_set')
    def _compute_fields_table(self):
        for record in self:
            try:
                fields_data = ast.literal_eval(record.field_set or "[]")
                fields_data = [f for f in fields_data if f.get('state') == 'visible']
                
                if (len(fields_data) == 0):
                    record.fields_table = ''
                    return

                rows = "".join(
                    f"<tr><td>{f['name']}</td><td>{f['type']}</td></tr>"
                    for f in fields_data
                )
                    
                record.fields_table = f"""
                    <table class="table table-sm table-bordered">
                        <thead><tr><th>Name</th><th>Type</th></tr></thead>
                        <tbody>{rows}</tbody>
                    </table>
                """
            except Exception as e:
                print(e);
                record.fields_table = "<p style='color:red;'>Invalid field data</p>"


class ImportDataManager(models.TransientModel):
    _name = 'inventory.import_data'
    _description = 'Import Data Manager'

    token = fields.Char(string="API Token", required=True)

    def import_data_call(self):
        self.ensure_one()
        
        api_host = os.environ.get("API_HOST")
        api_url = f"{api_host}/api/v1/odoo/inventory?token={self.token}"

        try:
            response = requests.get(api_url)
            response.raise_for_status()
            data = response.json()
            agg_values = data.get('aggValues')
            popular_values = data.get('popularValues')
            inventory_id = data.get('id')
            
            record = self.env['inventory.inventory'].search([('inventory_id', '=', inventory_id)], limit=1)
            if record:
                record.unlink()
            
            self.env['inventory.inventory'].create({
                'title': data.get('title'),
                'field_set': data.get('fields'),
                'avg_value': agg_values.get('avg_overall'),
                'min_value': agg_values.get('min_overall'),
                'max_value': agg_values.get('max_overall'),
                'popular_values': json.dumps(popular_values),
                'inventory_id': inventory_id
            })
        except requests.exceptions.RequestException as e:
            raise models.UserError(f"API Import failed: {e}")

        return {'type': 'ir.actions.client', 'tag': 'reload'}
