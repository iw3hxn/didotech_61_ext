# -*- encoding: utf-8 -*-
##############################################################################
#
#    ServerPLM, Open Source Product Lifcycle Management System    
#    Copyright (C) 2016-2017 TechSpell srl (<http://techspell.eu>). All Rights Reserved
#
#    Created on: 2022-08-27
#    Author : Fabio Colognesi
#
#    This program is free software: you can redistribute it and/or modify
#    it under the terms of the GNU General Public License as published by
#    the Free Software Foundation, either version 3 of the License, or
#    (at your option) any later version.
#
#    THERE IS NO WARRANTY FOR THE PROGRAM, TO THE EXTENT PERMITTED BY 
#    APPLICABLE LAW. EXCEPT WHEN OTHERWISE STATED IN WRITING 
#    THE COPYRIGHT HOLDERS AND/OR OTHER PARTIES PROVIDE THE PROGRAM 
#    “AS IS” WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESSED OR IMPLIED, 
#    INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF 
#    MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE. 
#    THE ENTIRE RISK AS TO THE QUALITY AND PERFORMANCE OF THE 
#    PROGRAM IS WITH YOU. SHOULD THE PROGRAM PROVE DEFECTIVE, 
#    YOU ASSUME THE COST OF ALL NECESSARY SERVICING, REPAIR OR CORRECTION.
#    
#    IN NO EVENT UNLESS REQUIRED BY APPLICABLE LAW OR AGREED TO IN 
#    WRITING WILL ANY COPYRIGHT HOLDER, OR ANY OTHER PARTY WHO MODIFIES 
#    AND/OR CONVEYS THE PROGRAM AS PERMITTED ABOVE, BE LIABLE TO YOU FOR 
#    DAMAGES, INCLUDING ANY GENERAL, SPECIAL, INCIDENTAL OR CONSEQUENTIAL
#    DAMAGES ARISING OUT OF THE USE OR INABILITY TO USE THE PROGRAM 
#    (INCLUDING BUT NOT LIMITED TO LOSS OF DATA OR DATA BEING RENDERED 
#    INACCURATE OR LOSSES SUSTAINED BY YOU OR THIRD PARTIES OR A FAILURE
#    OF THE PROGRAM TO OPERATE WITH ANY OTHER PROGRAMS), EVEN IF SUCH 
#    HOLDER OR OTHER PARTY HAS BEEN ADVISED OF THE POSSIBILITY OF SUCH 
#    DAMAGES.
#
#    See the GNU General Public License for more details.
#    You should have received a copy of the GNU General Public License
#    along with this program.  If not, see <http://www.gnu.org/licenses/>.
#
##############################################################################

from osv import fields, osv

class StockMove(osv.osv):
    _inherit = "stock.move"
    _description = "Stock Move"

    def Refresh(self, cr, uid, request=None, context=None):
        """
            Refreshes Materialized Views.
        """
        cr.execute("REFRESH MATERIALIZED VIEW latest_movements")
        return False

    def InitialRefresh(self, cr, uid, request=None, context=None):
        """
            Refreshes Materialized Views.
        """
        cr.execute("REFRESH MATERIALIZED VIEW initial_movements")
        return False

    def init(self, cr):
        """
            Creates views for external Clients.
        """
        dbuser = "giolo_odoo_12"
        cr.execute(
            """
                DROP MATERIALIZED VIEW IF EXISTS latest_movements;
                CREATE MATERIALIZED VIEW latest_movements AS (
                    SELECT create_date, direction, location_id, location_dest_id, product_id, sum(product_qty) AS product_qty FROM stock_move
                        WHERE direction IN ('+' , '-', '=')
                        AND create_date >  (CURRENT_DATE - INTERVAL '1 day')
                        GROUP BY direction,location_id, location_dest_id,product_id, create_date
                        ORDER BY create_date
                );
            """)
        cr.execute("CREATE INDEX IF NOT EXISTS idx_latest_movements_product_id ON latest_movements (product_id);")
        cr.execute("CREATE INDEX IF NOT EXISTS idx_latest_movements_location_id ON latest_movements (location_id);")
        cr.execute("CREATE INDEX IF NOT EXISTS idx_latest_movements_location_dest_id ON latest_movements (location_dest_id);")

###    Repairing inventoried from 05-09-2022 to execution
        dbuser = "giolo_odoo_12"
        cr.execute(
            """
                DROP MATERIALIZED VIEW IF EXISTS inventoried_movements;
                CREATE MATERIALIZED VIEW inventoried_movements AS (
                    SELECT create_date, direction, location_id, location_dest_id, product_id, sum(product_qty) AS product_qty FROM stock_move
                        WHERE direction IN ('+' , '-', '=')
                        AND create_date >  '2022-09-05 12:00:00'
                        GROUP BY direction,location_id, location_dest_id,product_id, create_date
                        ORDER BY create_date
                );
            """)
        cr.execute("CREATE INDEX IF NOT EXISTS idx_inventoried_movements_product_id ON inventoried_movements (product_id);")
        cr.execute("CREATE INDEX IF NOT EXISTS idx_inventoried_movements_location_id ON inventoried_movements (location_id);")
        cr.execute("CREATE INDEX IF NOT EXISTS idx_inventoried_movements_location_dest_id ON inventoried_movements (location_dest_id);")
###    Repairing inventoried from 05-09-2022 to execution

        cr.execute(
            """
                DROP MATERIALIZED VIEW IF EXISTS initial_movements;
                CREATE MATERIALIZED VIEW initial_movements AS (
                    SELECT product_id, location_id, sum(qty_in - qty_out) AS qty FROM stock_move_group
                        GROUP BY product_id, location_id
                        ORDER BY product_id
                );
            """)
        cr.execute("CREATE INDEX IF NOT EXISTS idx_initial_movements_product_id ON initial_movements (product_id);")
        cr.execute("CREATE INDEX IF NOT EXISTS idx_initial_movements_location_id ON initial_movements (location_id);")

        cr.execute(
            """
                DROP MATERIALIZED VIEW IF EXISTS xxx_stock_locations;
                CREATE MATERIALIZED VIEW xxx_stock_locations AS (
                    SELECT id, name FROM stock_location
                        WHERE id in (11,12,13,14,15,16,26)
                );
            """)

        cr.execute("GRANT SELECT  ON TABLE initial_movements   TO {dbuser}".format(dbuser=dbuser))
        cr.execute("GRANT SELECT  ON TABLE latest_movements    TO {dbuser}".format(dbuser=dbuser))
        cr.execute("GRANT SELECT  ON TABLE inventoried_movements    TO {dbuser}".format(dbuser=dbuser))
        cr.execute("GRANT SELECT  ON TABLE xxx_stock_locations TO {dbuser}".format(dbuser=dbuser))

    def StockMainParameters(self, cr, uid, request=None, context=None):
###  Calcolo Giacenza Media
        dbuser = "giolo_odoo_12"
        cr.execute(
            """
                DROP MATERIALIZED VIEW IF EXISTS xxx_product_stock_moves;
                CREATE MATERIALIZED VIEW xxx_product_stock_moves AS    (
                    SELECT product_id, direction, create_date, product_qty FROM stock_move
                        WHERE direction in ('+','-')
                        and create_date > '2022-01-01'
                        and create_date < '2022-07-01'
                        group by product_id, create_date, direction, product_qty
                        order by product_id
                );

                CREATE OR REPLACE FUNCTION product_average_stock_cycle () RETURNS VOID AS $$
                DECLARE
                    product integer;
                    product_date date;
                    product_items float;
                    way char;
                    daylong integer;
                    periods integer;
                    somma integer;
                    last_date date;
                    start_date date;
                    pivot_date date;
                BEGIN
                    start_date := to_date('2022-01-01', 'YYYY-MM-DD');
                    FOR product IN SELECT distinct(product_id) FROM xxx_product_stock_moves LOOP
                        somma := 0;
                        periods := 1;
                        pivot_date := start_date;
                        last_date := pivot_date;
                        FOR way,product_date,product_items IN SELECT direction,create_date,product_qty FROM xxx_product_stock_moves WHERE product_id = product order by create_date LOOP
                            if way = '+' then
                                pivot_date := last_date;
                                last_date := product_date;
                            end if;
                            daylong := (product_date - pivot_date) as days;
                            somma := somma + (product_items * daylong);
                            periods := periods + daylong;
                        END LOOP;
                        insert into xxx_product_average_stock (product_id, average) values  (product, (somma/periods) );
                    END LOOP;
                    RETURN;
                END;
                $$ LANGUAGE plpgsql;
                
                DROP TABLE IF EXISTS xxx_product_average_stock;
                CREATE TABLE xxx_product_average_stock
                (
                 product_id     integer,
                 average         float
                );
                select product_average_stock_cycle();
            """)


###  Calcolo Lotto Medio
        cr.execute(
            """
                DROP MATERIALIZED VIEW IF EXISTS xxx_product_moves;
                CREATE MATERIALIZED VIEW xxx_product_moves AS (
                SELECT product_id, sum(product_qty), count(product_qty), CAST((sum(product_qty)/count(product_qty)) as integer) as mean FROM stock_move
                WHERE direction = '+'
                and create_date > '2022-01-01'
                and create_date < '2022-07-01'
                and product_id in (
                 select product_id from stock_move
                    WHERE direction = '+'
                    and create_date > '2022-01-01'
                    and create_date < '2022-07-01'
                )
                group by product_id, product_qty
                order by product_id
                );

                CREATE OR REPLACE FUNCTION xxx_product_size_lots_cycle () RETURNS VOID AS $$
                DECLARE
                    product integer;
                    cntprod integer;
                    somma integer;
                    cnt integer;
                BEGIN
                    FOR product IN SELECT distinct(product_id) FROM xxx_product_moves LOOP
                    somma := 0;
                    cnt := 1;
                         FOR cntprod IN SELECT mean FROM xxx_product_moves WHERE product_id = product LOOP
                              somma := somma + cntprod;
                              cnt := cnt + 1;
                       END LOOP;
                       cnt := cnt - 1;
                       insert into xxx_product_size_lots (product_id,average) values (product, cast((somma/cnt) as integer));
                    END LOOP;
                    RETURN;
                END;
                $$ LANGUAGE plpgsql;

                DROP TABLE IF EXISTS xxx_product_size_lots;
                CREATE TABLE xxx_product_size_lots
                (
                 product_id  integer,
                 average        integer
                );
                select xxx_product_size_lots_cycle();
            """)

###  Calcolo Lead Time per fornitore
        cr.execute(
            """
                DROP MATERIALIZED VIEW IF EXISTS xxx_base_lead_time CASCADE;
                CREATE MATERIALIZED VIEW xxx_base_lead_time AS (
                select d.id, d.name, d.date_order, a.ddt_in_date, c.id as line_id, d.partner_id, c.product_id, (a.ddt_in_date - d.date_order) AS days from purchase_order d, purchase_order_line c, stock_move b, stock_picking a, res_partner aa, product_product bb
                    where 
                            d.id = c.order_id
                    and aa.id = d.partner_id
                    and bb.id = c.product_id
                    and d.create_date > '2022-01-01'
                    and d.create_date < '2022-07-01'
                    and c.id = b.purchase_line_id
                    and c.product_id = b.product_id
                    and b.picking_id = a.id
                    and a.id in 
                            (
                            SELECT id FROM stock_picking
                            WHERE 
                            type = 'in'
                            and state = 'done'
                            and ddt_in_date is not null
                            and create_date > '2022-01-01'
                            and create_date < '2022-07-01'
                            )
                    order by d.name
                );

                DROP MATERIALIZED VIEW IF EXISTS xxx_partner_product_lead_time CASCADE;
                CREATE MATERIALIZED VIEW xxx_partner_product_lead_time AS (
                    select distinct(partner_id), product_id, days from xxx_base_lead_time where product_id in 
                      (
                        select product_id from ext_partner
                        group by product_id
                        having count(product_id)>1
                        )
                        and days >= 0
                        order by product_id
                );


                CREATE OR REPLACE FUNCTION xxx_partner_product_lead_time_cycle () RETURNS VOID AS $$
                DECLARE
                    partner integer;
                    product integer;
                    cntdays integer;
                    somma integer;
                    cnt integer;
                BEGIN
                    FOR partner IN SELECT distinct(partner_id) FROM xxx_partner_product_lead_time LOOP
                        FOR product IN SELECT distinct(product_id) FROM xxx_partner_product_lead_time WHERE partner_id = partner LOOP
                            somma := 0;
                            cnt := 0;
                            FOR cntdays IN SELECT days FROM xxx_partner_product_lead_time WHERE product_id = product and partner_id = partner LOOP
                                somma := somma + cntdays;
                                cnt := cnt + 1;
                               END LOOP;
                               if cnt < 1 then
                                   cnt := 1;
                               end if;
                               insert into xxx_partner_product_lead_time_means (partner_id,product_id,average) values (partner, product, cast((somma/cnt) as integer));
                           END LOOP;
                    END LOOP;
                    RETURN;
                END;
                $$ LANGUAGE plpgsql;

                DROP TABLE IF EXISTS xxx_partner_product_lead_time_means;
                CREATE TABLE xxx_partner_product_lead_time_means
                (
                 partner_id  integer,
                 product_id  integer,
                 average     integer
                );
                
                select xxx_partner_product_lead_time_cycle();
            """)

        cr.execute("GRANT SELECT  ON TABLE xxx_product_average_stock             TO {dbuser}".format(dbuser=dbuser))
        cr.execute("GRANT SELECT  ON TABLE xxx_product_size_lots                 TO {dbuser}".format(dbuser=dbuser))
        cr.execute("GRANT SELECT  ON TABLE xxx_partner_product_lead_time_means   TO {dbuser}".format(dbuser=dbuser))

