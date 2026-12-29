import { PageHead, Tabs } from "../../components/ui";
import { useWorkspace } from "../../workspace/WorkspaceContext";

/** The Catalogue and the Style Lab are one place with two tabs. */
export function StylesHead({ tab }: { tab: "styles" | "lab" }) {
  const { setPage } = useWorkspace();
  return (
    <>
      <PageHead title="Styles" sub="Pick a way of editing, or teach Elio one from a reel." />
      <Tabs
        label="Styles"
        tabs={[{ id: "styles", label: "Catalogue" }, { id: "lab", label: "Style Lab" }]}
        value={tab}
        onChange={setPage}
      />
    </>
  );
}
