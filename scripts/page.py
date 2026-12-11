# IMPORTING NECESSARY LIBRARIES

import os
from pathlib import Path

from bs4 import BeautifulSoup
from config import *
from jinja2 import Environment, FileSystemLoader


class Page:
    def __init__(self, src_path: Path):
        self.src_path = src_path
        self.file_bare = (
            src_path.name
        )  # For passing file through first JinJa2 env for meta input
        self.file_name = src_path.name[SRC_PREFIX:]  # For url path
        self.meta_data = self.extract_page_meta()

        for attribute, value in self.meta_data.items():
            setattr(self, attribute, value)

        self.output_path, self.nav_links = self.update_paths()
        self.page_content = self.extract_page_content()

    def extract_page_meta(self) -> dict:
        """
        Parse a single source file and pull out:
            - all the meta attribute values as key value pairs

        Raises ValueError if a required element is missing, so a malformed src file
        fails the build loudly instead of silently producing a broken page.
        """

        soup = BeautifulSoup(self.src_path.read_text(encoding="utf-8"), "html.parser")

        # Find and obtain relevant tags and attributes
        meta_data = {}
        all_meta_tags = soup.find_all("meta")
        for tag in all_meta_tags:
            for attribute, value in tag.attrs.items():
                if attribute is None:
                    raise ValueError(f"{self.src_path.name} is missing a <meta> tag")
                meta_data[attribute] = value

        return meta_data

    def update_paths(self):
        """
        Parse a single source file and output the pathway and nav links.

        Raises a value error id page_type artribute is missing from meta tags.
        """
        page_type = getattr(self, "page_type", None)
        if page_type == None:
            raise ValueError(f"{self.file_name} is missing the page_type attribute.")

        match page_type:
            case "home":
                output_path = OUTPUT_DIR / self.file_name  # Handles home page
            case "diary":
                temp_path = (
                    OUTPUT_DIR / PAGE / str(getattr(self, "data_category", None))
                )  # Creates path for each diary page
                temp_path.mkdir(parents=True, exist_ok=True)
                output_path = temp_path / self.file_name
            case "article":
                temp_path = (
                    OUTPUT_DIR / PAGE / str(getattr(self, "data_category", None))
                )
                temp_path /= str(
                    getattr(self, "year", None)
                )  # Handles entried within each diary page
                temp_path.mkdir(parents=True, exist_ok=True)
                output_path = temp_path / self.file_name
            case _:
                output_path = OUTPUT_DIR / self.file_name

        rel_path = output_path.parent.relative_to(OUTPUT_DIR)
        nav_links = {
            category: Path(os.path.relpath(target, start=rel_path)).as_posix()
            for category, target in NAV_TARGETS.items()
        }
        return output_path, nav_links

    def input_page_meta(self):
        """
        Parse single page with missing data through JinJa2 environment to input meta data into placeholders.
        """

        # Initiate JinJa2 Environment to input meta data into placeholders
        env = Environment(
            loader=FileSystemLoader(SRC_DIR),
            autoescape=False,
        )
        template = env.get_template(self.file_bare)

        # Use extracted content to input meta data into template
        rendered_html = template.render(**self.meta_data)

        self.output_path.write_text(rendered_html, encoding="utf-8")

        return self.output_path

    def extract_page_content(self) -> dict:
        """
        Parse a single source file and pull out:
        - page_title: plain text from <title>
        - style_sheet: all <link> elements as HTML
        - main_body: the inner HTML of <main>, as a raw string

        Raises ValueError if a required element is missing, so a malformed src file
        fails the build loudly instead of silently producing a broken page.
        """
        page_with_meta = self.input_page_meta()

        soup = BeautifulSoup(page_with_meta.read_text(encoding="utf-8"), "html.parser")

        title_tag = soup.find("title")
        link_tags_stylesheet = soup.find_all("link")
        main_tag = soup.find("main")

        if title_tag is None or not link_tags_stylesheet or main_tag is None:
            raise ValueError(
                f"{self.file_bare} is missing a <title>,<link> or <main> tag"
            )

        page_title = title_tag.get_text(strip=True)
        style_sheet = "\n".join(link.decode().strip() for link in link_tags_stylesheet)
        main_body = main_tag.decode().strip()

        page_content = {
            "page_title": page_title,
            "style_sheet": style_sheet,
            "main_body": main_body,
        }

        return page_content

    def create_page(self):
        """
        Parse updated page cotent into template.
        """
        # Initiate JinJa2 Environment to parse html data into template
        env = Environment(
            loader=FileSystemLoader(TEMPLATE_DIR),
            autoescape=False,  # main_body contains real HTML; we don't want it escaped
        )
        template = env.get_template(BASE_TEMPLATE)

        # Extract content to (1) update templates, and (2) generate dynamic paths
        rendered_html = template.render(**self.page_content, nav_links=self.nav_links)

        self.output_path.write_text(rendered_html, encoding="utf-8")
