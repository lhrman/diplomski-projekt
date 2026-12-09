import AppLayout from "@/components/layout/app-layout";
import EcommercePage from "@/pages/main/dashboard/ecommerce";
import OverviewPage from "@/pages/rovd/overview";
import ConsoleBreaksPage from "@/pages/rovd/console-breaks";
import DeepDivesPage from "@/pages/rovd/deep-dives";
import PIDParametars from "@/pages/rovd/pid-parametars";
import AutoMode from "@/pages/rovd/auto-heading";
import { BlankPage, Error404Page } from "@/pages/main/pages";
import BasicTablesPage from "@/pages/main/tables/basic-tables";
import BarChartPage from "@/pages/others/charts/bar-chart";
import LineChartPage from "@/pages/others/charts/line-chart";
import Badges from "@/pages/others/ui-elements/badges";
import Buttons from "@/pages/others/ui-elements/buttons";
import Images from "@/pages/others/ui-elements/images";
import Videos from "@/pages/others/ui-elements/videos";
import "flatpickr/dist/flatpickr.css";
import { Route, Routes } from "react-router";

export default function App() {
  return (
    <Routes>
      {/* Dashboard Layout */}
      <Route element={<AppLayout />}>
        <Route index element={<OverviewPage />} />
        <Route path="/console-breaks" element={<ConsoleBreaksPage />} />
        <Route path="/deep-dives" element={<DeepDivesPage />} />
        <Route path="/auto-modes" element={<AutoMode />} />
        <Route path="/pid-parametars" element={<PIDParametars />} />
        <Route path="/ecommerce" element={<EcommercePage />} />

        {/* Others Page */}
        <Route path="/blank" element={<BlankPage />} />

        {/* Tables */}
        <Route path="/basic-tables" element={<BasicTablesPage />} />

        {/* Ui Elements */}
        <Route path="/badge" element={<Badges />} />
        <Route path="/buttons" element={<Buttons />} />
        <Route path="/images" element={<Images />} />
        <Route path="/videos" element={<Videos />} />

        {/* Charts */}
        <Route path="/line-chart" element={<LineChartPage />} />
        <Route path="/bar-chart" element={<BarChartPage />} />
      </Route>

      {/* Full-width / Error / Status Pages */}
      <Route path="/error-404" element={<Error404Page />} />

      {/* Fallback Route */}
      <Route path="*" element={<Error404Page />} />
    </Routes>
  );
}
