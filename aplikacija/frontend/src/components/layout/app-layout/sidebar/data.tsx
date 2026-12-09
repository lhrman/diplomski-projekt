import {
  AlertIcon,
  BoxIcon,
  DatabaseIcon,
  LayoutGridIcon,
  PageIcon,
  PieChartIcon,
  TableIcon,
  TargetIcon,
} from "@/icons";
import type { NavItem } from "./types";

export const navItems: NavItem[] = [
  {
    icon: <DatabaseIcon className="size-6" />,
    key: "overview",
    path: "/",
  },
  {
    icon: <AlertIcon className="size-6" />,
    key: "consoleBreaks",
    path: "/console-breaks",
  },
  {
    icon: <TargetIcon className="size-6" />,
    key: "deepDives",
    path: "/deep-dives",
  },

   {
    icon: <TargetIcon className="size-6" />,
    key: "pidParametars",
    path: "/pid-parametars",
  },
   {
    icon: <TargetIcon className="size-6" />,
    key: "autoModes",
    path: "/auto-modes",
  },
  {
    icon: <LayoutGridIcon className="size-6" />,
    key: "dashboard",
    subItems: [{ key: "ecommerceHome", path: "/ecommerce" }],
  },
  {
    key: "tables",
    icon: <TableIcon className="size-6" />,
    subItems: [{ key: "basicTables", path: "/basic-tables", pro: false }],
  },
  {
    key: "pages",
    icon: <PageIcon className="size-6" />,
    subItems: [
      { key: "blankPage", path: "/blank" },
      { key: "error404", path: "/error-404" },
    ],
  },
];

export const othersItems: NavItem[] = [
  {
    icon: <PieChartIcon className="size-6" />,
    key: "charts",
    subItems: [
      { key: "lineChart", path: "/line-chart", pro: false },
      { key: "barChart", path: "/bar-chart", pro: false },
    ],
  },
  {
    icon: <BoxIcon className="size-6" />,
    key: "uiElements",
    subItems: [
      { key: "badge", path: "/badge" },
      { key: "buttons", path: "/buttons" },
      { key: "images", path: "/images" },
      { key: "videos", path: "/videos" },
    ],
  },
];

export const supportItems: NavItem[] = [];
