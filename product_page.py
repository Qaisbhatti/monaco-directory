import asyncio
import aiohttp
import aiofiles
import json
import re
from bs4 import BeautifulSoup
from typing import Optional


def parse_html_to_dict(html: str, product_id: str) -> Optional[dict]:
    """Parse HTML response and extract company data into a dictionary."""
    try:
        soup = BeautifulSoup(html, 'html.parser')

        # Check if the page has company data
        fiche_detail = soup.find('div', class_='fiche-detail')
        if not fiche_detail:
            return None

        # Extract company name
        company_name = ""
        title_elem = fiche_detail.find('h1', class_='titre')
        if title_elem:
            company_name = title_elem.get_text(strip=True)

        # Extract identity information (tab1)
        tab1 = soup.find('div', id='tab1')
        identity = {}
        legal_info = {}

        if tab1:
            tab1_text = tab1.get_text(separator='\n', strip=True)

            # Address extraction
            address_parts = []
            td_elements = tab1.find_all('td')
            if td_elements:
                first_td = td_elements[0]
                first_td_html = str(first_td)

                # Extract address before "Tél"
                address_match = re.search(r'<strong>Adresse\s*:</strong><br/?>\s*(.*?)<strong>Tél', first_td_html, re.DOTALL)
                if address_match:
                    address_raw = address_match.group(1)
                    address_raw = re.sub(r'<br\s*/?>', '\n', address_raw)
                    address_raw = re.sub(r'<[^>]+>', '', address_raw)
                    address_parts = [line.strip() for line in address_raw.split('\n') if line.strip()]

            identity['address'] = address_parts if address_parts else None

            # Phone
            phone_match = re.search(r"Tél.*?standard.*?:\s*<a[^>]*>([^<]+)</a>", str(tab1), re.IGNORECASE)
            if not phone_match:
                phone_match = re.search(r"Tél.*?:\s*([+\d\s]+)", tab1_text, re.IGNORECASE)
            identity['phone'] = phone_match.group(1).strip() if phone_match else None

            # Fax
            fax_match = re.search(r"Fax\s*:\s*([+\d\s]+)", tab1_text, re.IGNORECASE)
            identity['fax'] = fax_match.group(1).strip() if fax_match else None

            # Email
            email_link = tab1.find('a', href=re.compile(r'^mailto:'))
            if email_link and email_link.get_text(strip=True):
                identity['email'] = email_link.get_text(strip=True)
            else:
                identity['email'] = None

            # Website
            website_link = tab1.find('a', href=re.compile(r'^http'), target='_blank')
            if website_link:
                identity['website'] = website_link.get_text(strip=True)
            else:
                identity['website'] = None

            # Logo
            logo_img = tab1.find('img')
            if logo_img and logo_img.get('src'):
                identity['logo'] = logo_img.get('src')
            else:
                identity['logo'] = None

            # Legal information
            legal_form_match = re.search(r"Forme\s*juridique\s*:\s*([^\n]+)", tab1_text)
            legal_info['legal_form'] = legal_form_match.group(1).strip() if legal_form_match else None

            capital_match = re.search(r"Capital\s*Social\s*:\s*([^\n]+)", tab1_text)
            legal_info['share_capital'] = capital_match.group(1).strip() if capital_match else None

            creation_match = re.search(r"Date\s*de\s*Création\s*:\s*(\d+)", tab1_text)
            legal_info['creation_date'] = creation_match.group(1).strip() if creation_match else None

            rc_match = re.search(r"RC\s*:\s*([^\n]+)", tab1_text)
            legal_info['registration_number'] = rc_match.group(1).strip() if rc_match else None

            naf_match = re.search(r"Code\s*NAF\*?\s*:\s*([^\n]+)", tab1_text)
            legal_info['naf_code'] = naf_match.group(1).strip() if naf_match else None

            intitule_match = re.search(r"Intitulé\s*:\s*([^\n]+)", tab1_text)
            legal_info['naf_description'] = intitule_match.group(1).strip() if intitule_match else None

            effectif_match = re.search(r"Effectif\s*:\s*(\d+)", tab1_text)
            legal_info['employees'] = int(effectif_match.group(1)) if effectif_match else None

            ca_match = re.search(r"CA\s*:\s*([^\n]+)", tab1_text)
            ca_value = ca_match.group(1).strip() if ca_match else None
            legal_info['turnover'] = ca_value if ca_value and ca_value != '-' else None

            ca_export_match = re.search(r"CA\s*à\s*l'Export\s*:\s*([^\n]+)", tab1_text)
            ca_export_value = ca_export_match.group(1).strip() if ca_export_match else None
            legal_info['export_turnover'] = ca_export_value if ca_export_value and ca_export_value != '-' else None

            tva_match = re.search(r"N°TVA\s*Intracommunautaire\s*:\s*([^\n]+)", tab1_text)
            legal_info['vat_number'] = tva_match.group(1).strip() if tva_match else None

        # Extract contacts (tab2)
        tab2 = soup.find('div', id='tab2')
        contacts = []

        if tab2:
            contact_blocks = tab2.find_all('div', class_='ligne')
            for block in contact_blocks:
                contact = {}
                block_text = block.get_text(separator='\n', strip=True)

                # Contact number
                contact_num_match = re.search(r"Contact\s*n°\s*(\d+)", block_text)
                contact['number'] = int(contact_num_match.group(1)) if contact_num_match else None

                # Name
                name_elem = block.find('h4')
                if name_elem:
                    full_name = name_elem.get_text(strip=True)
                    title_match = re.match(r"^(M\.|Mme|Mlle|Mr\.?|Mrs\.?)\s*", full_name)
                    if title_match:
                        contact['title'] = title_match.group(1)
                        contact['name'] = full_name[title_match.end():].strip()
                    else:
                        contact['title'] = None
                        contact['name'] = full_name

                # Function/Position
                function_match = re.search(r"Fonction\s*:\s*([^\n]+)", block_text)
                contact['position'] = function_match.group(1).strip() if function_match else None

                # Phone
                tel_match = re.search(r"Téléphone\s*:\s*([+\d\s]+)", block_text)
                contact['phone'] = tel_match.group(1).strip() if tel_match and tel_match.group(1).strip() else None

                # Mobile
                mobile_match = re.search(r"Mobile\s*:\s*([+\d\s]+)", block_text)
                contact['mobile'] = mobile_match.group(1).strip() if mobile_match and mobile_match.group(1).strip() else None

                # Email
                email_link = block.find('a', href=re.compile(r'^mailto:'))
                if email_link and email_link.get_text(strip=True):
                    contact['email'] = email_link.get_text(strip=True)
                else:
                    contact['email'] = None

                contacts.append(contact)

        # Extract activities (tab3)
        tab3 = soup.find('div', id='tab3')
        activities = {}

        if tab3:
            tab3_text = tab3.get_text(separator='\n', strip=True)

            types_match = re.search(r"Types\s*d'activités\s*:\s*\n?([^\n]+)", tab3_text)
            activities['types'] = types_match.group(1).strip() if types_match else None

            zone_match = re.search(r"Zone\s*d'Activité\s*:\s*\n?([^\n]+)", tab3_text)
            zone_value = zone_match.group(1).strip() if zone_match else None
            activities['activity_zone'] = zone_value if zone_value and zone_value != '-' else None

            marques_match = re.search(r"Marques\s*/\s*Enseignes\s*commerciales\s*:\s*\n?([^\n]+)", tab3_text)
            marques_value = marques_match.group(1).strip() if marques_match else None
            activities['brands'] = marques_value if marques_value and marques_value != '-' else None

            import_pays_match = re.search(r"Pays\s*d'Import\s*:\s*\n?([^\n]+)", tab3_text)
            import_pays_value = import_pays_match.group(1).strip() if import_pays_match else None
            activities['import_countries'] = import_pays_value if import_pays_value and import_pays_value not in ['-', ''] else None

            import_prod_match = re.search(r"Produits\s*/\s*Services\s*importés\s*:\s*\n?([^\n]+)", tab3_text)
            import_prod_value = import_prod_match.group(1).strip() if import_prod_match else None
            activities['imported_products_services'] = import_prod_value if import_prod_value and import_prod_value != '-' else None

            export_pays_match = re.search(r"Pays\s*d'Export\s*:\s*\n?([^\n]+)", tab3_text)
            export_pays_value = export_pays_match.group(1).strip() if export_pays_match else None
            activities['export_countries'] = export_pays_value if export_pays_value and export_pays_value not in ['-', ''] else None

            export_prod_match = re.search(r"Produits\s*/\s*Services\s*exportés\s*:\s*\n?([^\n]+)", tab3_text)
            export_prod_value = export_prod_match.group(1).strip() if export_prod_match else None
            activities['exported_products_services'] = export_prod_value if export_prod_value and export_prod_value != '-' else None

            filiales_match = re.search(r"Principales\s*filiales.*?:\s*\n?([^\n]+)", tab3_text)
            filiales_value = filiales_match.group(1).strip() if filiales_match else None
            activities['foreign_subsidiaries'] = filiales_value if filiales_value and filiales_value != '-' else None

            groupe_match = re.search(r"Appartenance\s*à\s*un\s*groupe\s*international\s*:\s*\n?([^\n]+)", tab3_text)
            groupe_value = groupe_match.group(1).strip() if groupe_match else None
            activities['international_group'] = groupe_value if groupe_value and groupe_value not in ['-', ''] else None

            banques_match = re.search(r"Banques\s*:\s*\n?([^\n]+)", tab3_text)
            banques_value = banques_match.group(1).strip() if banques_match else None
            activities['banks'] = banques_value if banques_value and banques_value not in ['-', ''] else None

            syndicat_match = re.search(r"Adhérent.*?Syndicat.*?:\s*\n?([^\n]+)", tab3_text)
            syndicat_value = syndicat_match.group(1).strip() if syndicat_match else None
            activities['professional_organizations'] = syndicat_value if syndicat_value and syndicat_value not in ['-', ''] else None

            certif_match = re.search(r"Certifications\s*:\s*\n?([^\n]+)", tab3_text)
            certif_value = certif_match.group(1).strip() if certif_match else None
            activities['certifications'] = certif_value if certif_value and certif_value != '-' else None

            superficie_match = re.search(r"Superficie.*?locaux.*?:\s*\n?([^\n]+)", tab3_text)
            superficie_value = superficie_match.group(1).strip() if superficie_match else None
            activities['premises_area'] = superficie_value if superficie_value and superficie_value not in ['-', ''] else None

            update_match = re.search(r"Dernière\s*mise\s*à\s*jour\s*:\s*([^\n]+)", tab3_text)
            last_update = update_match.group(1).strip() if update_match else None
        else:
            last_update = None

        # Build the result dictionary
        result = {
            'id': product_id,
            'company_name': company_name,
            'identity': identity,
            'legal_information': legal_info,
            'contacts': contacts,
            'activities': activities,
            'last_update': last_update
        }

        return result

    except Exception as e:
        print(f"Error parsing HTML for product {product_id}: {e}")
        return None


async def fetch_data(session: aiohttp.ClientSession, page: str, product_id: str, semaphore: asyncio.Semaphore) -> Optional[dict]:
    """Fetch data for a single product and return parsed dictionary."""

    cookies = {
        'PHPSESSID': 'e1jlasnh3vmari2ash5d8davrm',
    }

    headers = {
        'accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
        'accept-language': 'en-US,en;q=0.9',
        'priority': 'u=0, i',
        'sec-ch-ua': '"Google Chrome";v="143", "Chromium";v="143", "Not A(Brand";v="24"',
        'sec-ch-ua-mobile': '?0',
        'sec-ch-ua-platform': '"Windows"',
        'sec-fetch-dest': 'document',
        'sec-fetch-mode': 'navigate',
        'sec-fetch-site': 'none',
        'sec-fetch-user': '?1',
        'upgrade-insecure-requests': '1',
        'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36',
    }

    params = {
        'page': page,
        'id': product_id,
    }

    async with semaphore:
        try:
            async with session.get(
                'https://monaco-directory.com/index.php',
                params=params,
                cookies=cookies,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=30)
            ) as response:
                print(f"Fetched product {product_id}: {response.status}")

                if response.status == 200:
                    html = await response.text()
                    return parse_html_to_dict(html, product_id)
                else:
                    print(f"Failed to fetch product {product_id}: HTTP {response.status}")
                    return None

        except asyncio.TimeoutError:
            print(f"Timeout fetching product {product_id}")
            return None
        except Exception as e:
            print(f"Error fetching product {product_id}: {e}")
            return None


async def save_results(results: list, output_file: str):
    """Save results to JSON file."""
    async with aiofiles.open(output_file, 'w', encoding='utf-8') as f:
        await f.write(json.dumps(results, indent=2, ensure_ascii=False))
    print(f"Saved {len(results)} products to {output_file}")


async def main():
    # Read input JSON file
    input_file = "products_ids.json"
    output_file = "products_output.json"

    async with aiofiles.open(input_file, 'r', encoding='utf-8') as f:
        content = await f.read()
        products_ids = json.loads(content)

    print(f"Loaded {len(products_ids)} products to fetch")

    # Semaphore to limit concurrent requests (avoid overloading server)
    semaphore = asyncio.Semaphore(5)

    # Create aiohttp session
    connector = aiohttp.TCPConnector(limit=10)
    async with aiohttp.ClientSession(connector=connector) as session:
        # Create tasks for all products
        tasks = [
            fetch_data(session, product['page'], product['id'], semaphore)
            for product in products_ids
        ]

        # Execute all tasks concurrently
        results = await asyncio.gather(*tasks)

    # Filter out None results and collect successful parses
    valid_results = [r for r in results if r is not None]

    print(f"Successfully parsed {len(valid_results)} out of {len(products_ids)} products")

    # Save results to output JSON file
    await save_results(valid_results, output_file)


if __name__ == "__main__":
    asyncio.run(main())
